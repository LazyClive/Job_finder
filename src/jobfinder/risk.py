"""事件记录与风控闸门（PRD §2.2、§5 M3b、§9）。

硬红线：命中 limit_hit / captcha / ban_suspected → 全渠道停投 ≥72 小时；
只允许 BOSS + 猎聘；日上限 BOSS 10 / 猎聘 20；间隔 60–180 秒随机；
单次运行 ≤30 分钟；仅 09:00–21:00；命中即停、不重试、不换 IP、不改参数重跑。
平台阈值不公开，这些参数只是我方主动限制，不构成对平台风控的精确描述。
"""
import json
import random
import re

from . import db, errors, normalize, utils

EVENT_TYPES = ("limit_hit", "captcha", "ban_suspected", "error", "pause")
RISK_TYPES = ("limit_hit", "captcha", "ban_suspected")
PAUSE_HOURS = 72
SUPPORTED_PLATFORMS = ("BOSS", "猎聘")
DAY_CAPS = {"BOSS": 10, "猎聘": 20}
INTERVAL_MIN = 60
INTERVAL_MAX = 180
RUN_MAX_SECONDS = 1800
ACTIVE_START = 9
ACTIVE_END = 21

SENSITIVE_RE = re.compile(r"(?:cookie|token|session|passw(?:or)?d|authorization|凭据|密码)\s*[:=]?\s*\S+", re.I)


def _now_ts(now=None):
    if now is None:
        return utils.now_ts()
    return utils.parse_iso(now).timestamp()


def _now_iso(now=None):
    return now or utils.now_iso()


def normalize_platform(name):
    text = normalize.only_words(name)
    if "boss" in text:
        return "BOSS"
    if "猎聘" in text or "liepin" in text:
        return "猎聘"
    return str(name or "").strip() or ""


def redact(detail):
    return SENSITIVE_RE.sub("[REDACTED]", str(detail or ""))


def list_events(conn, lim=200):
    return db.dicts(conn.execute("SELECT * FROM events ORDER BY ts DESC LIMIT ?", (int(lim),)))


def add_event(conn, typ, platform="", detail="", now=None):
    if typ not in EVENT_TYPES:
        raise errors.JobFinderError("事件类型必须是 {0} 之一".format("/".join(EVENT_TYPES)))
    ts = _now_iso(now)
    plat = normalize_platform(platform) if platform else ""
    conn.execute("INSERT INTO events (ts, type, platform, detail) VALUES (?,?,?,?)", (ts, typ, plat, redact(detail)))
    conn.commit()
    return risk_state(conn, ts)


def risk_state(conn, now=None):
    now_ts = _now_ts(now)
    latest = conn.execute(
        "SELECT * FROM events WHERE type IN ('limit_hit','captcha','ban_suspected') ORDER BY ts DESC LIMIT 1"
    ).fetchone()
    out = {"paused": False, "paused_until": "", "reason": "", "latest_risk_event": None}
    if latest is not None:
        ev = dict(latest)
        out["latest_risk_event"] = ev
        paused_until = utils.parse_iso(ev["ts"]).timestamp() + PAUSE_HOURS * 3600
        out["paused_until"] = utils.iso_from_ts(paused_until)
        if paused_until > now_ts:
            out["paused"] = True
            out["reason"] = "命中风控事件 {0}（{1}）→ 全渠道停投 ≥{2} 小时（不重试、不换 IP、不改参数重跑）".format(
                ev["type"], ev["ts"], PAUSE_HOURS)
    return out


def used_today(conn, platform, now=None):
    now = _now_iso(now)
    today = now[:10]
    target = normalize_platform(platform)
    rows = conn.execute(
        "SELECT a.submitted_at, a.status, a.tool, j.source_platform FROM applications a JOIN jobs j ON j.id = a.job_id "
        "WHERE a.tool = 'get_jobs' AND a.submitted_at <> ''"
    )
    count = 0
    for row in rows:
        row = dict(row)
        if not str(row["submitted_at"]).startswith(today):
            continue
        if row["status"] in ("new", "matched", "confirmed"):
            continue
        if normalize_platform(row["source_platform"]) == target:
            count += 1
    return count


def last_submission(conn):
    row = conn.execute(
        "SELECT a.submitted_at, a.id FROM applications a WHERE a.tool = 'get_jobs' AND a.submitted_at <> '' ORDER BY a.submitted_at DESC LIMIT 1"
    ).fetchone()
    return dict(row) if row is not None else None


def _day_caps(conn):
    caps = dict(DAY_CAPS)
    try:
        rows = conn.execute("SELECT platform, daily_cap FROM platform_configs")
        for row in rows:
            row = dict(row)
            if row.get("platform") in caps and row.get("daily_cap") is not None:
                caps[row["platform"]] = max(0, min(caps[row["platform"]], int(row["daily_cap"])))
    except Exception:
        pass
    return caps


def cuont(conn, platform="", now=None):
    """风控面板摘要：当前状态 + 今日两个平台的额度使用。"""
    now = _now_iso(now)
    state = risk_state(conn, now)
    state["platforms"] = {}
    caps = _day_caps(conn)
    for plat in SUPPORTED_PLATFORMS:
        used = used_today(conn, plat, now)
        state["platforms"][plat] = {"cap": caps[plat], "used": used, "remaining": max(0, caps[plat] - used)}
    state["limits"] = {"interval_min": INTERVAL_MIN, "interval_max": INTERVAL_MAX, "run_max_seconds": RUN_MAX_SECONDS,
                       "active_start": ACTIVE_START, "active_end": ACTIVE_END}
    return state


def guard(conn, platform, now=None):
    """在调用 get_jobs 批量投递前检查闸门。返回 {ok, reasons, ...}。"""
    now_ts = _now_ts(now)
    now_iso = _now_iso(now)
    plat = normalize_platform(platform)
    reasons = []
    if plat not in SUPPORTED_PLATFORMS:
        reasons.append("平台不在 BOSS + 猎聘 范围内：{0}（智联/51job/拉勾已停止维护，不投入）".format(platform))
    state = risk_state(conn, now_iso)
    if state["paused"]:
        reasons.append(state["reason"])
    try:
        hour = utils.parse_iso(now_iso).hour
    except Exception:
        hour = 12
    if not (ACTIVE_START <= hour < ACTIVE_END):
        reasons.append("不在活跃时段 {0:02d}:00–{1:02d}:00，禁止深夜投递".format(ACTIVE_START, ACTIVE_END))
    caps = _day_caps(conn)
    used = used_today(conn, plat, now_iso) if plat in caps else 0
    cap = caps.get(plat, 0)
    if used >= cap:
        reasons.append("今日额度已满：{0} {1}/{2}".format(plat, used, cap))
    last = last_submission(conn)
    next_interval = random.randint(INTERVAL_MIN, INTERVAL_MAX)
    if last is not None:
        last_ts = utils.parse_iso(last["submitted_at"]).timestamp()
        elapsed = now_ts - last_ts
        if elapsed < INTERVAL_MIN:
            reasons.append("距上一次投递仅 {0:.0f} 秒，需随机间隔 {1}–{2} 秒".format(elapsed, INTERVAL_MIN, INTERVAL_MAX))
    return {"ok": not reasons, "platform": plat, "reasons": reasons, "used_today": used, "cap": cap,
            "remaining": max(0, cap - used), "suggested_interval_sec": next_interval,
            "run_max_seconds": RUN_MAX_SECONDS, "paused": state["paused"], "paused_until": state["paused_until"],
            "checked_at": now_iso}


def guard_or_raise(conn, platform, now=None):
    res = guard(conn, platform, now)
    if not res["ok"]:
        raise errors.RuleError("；".join(res["reasons"]))
    return res
