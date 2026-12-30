"""指标汇总（PRD §10）与 G1–G9 计算。"""
import os

from . import db, optimizations, paths, risk, scoring, utils

POST_SUBMIT = ("submitted", "replied", "interview", "offer", "rejected", "withdrawn", "expired")


def _pct(n, d):
    return None if not d else round(100.0 * n / d, 1)


def filed_logs_summary(conn):
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(duration_sec),0) AS sec, COALESCE(SUM(filled_fields),0) AS filled, "
        "COALESCE(SUM(corrected_fields),0) AS corrected FROM fill_logs"
    ).fetchone()
    n = row["n"]
    if not n:
        return {"sessions": 0, "avg_minutes": None, "field_accuracy": None, "target_minutes": 5, "target_accuracy": 95}
    avg_min = round(row["sec"] / 60.0 / n, 2)
    accuracy = round(100.0 * (row["filled"] - row["corrected"]) / row["filled"], 1) if row["filled"] else None
    return {"sessions": n, "avg_minutes": avg_min, "field_accuracy": accuracy, "target_minutes": 5, "target_accuracy": 95}


def get_metrics(conn):
    job_counts = {}
    for row in conn.execute("SELECT status, COUNT(*) AS c FROM jobs GROUP BY status"):
        job_counts[row["status"]] = row["c"]
    apps_by_status = {}
    for row in conn.execute("SELECT status, COUNT(*) AS c FROM applications GROUP BY status"):
        apps_by_status[row["status"]] = row["c"]
    total_jobs = conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"]
    total_apps = conn.execute("SELECT COUNT(*) AS c FROM applications").fetchone()["c"]
    submitted_rows = db.dicts(conn.execute(
        "SELECT a.*, j.dedup_key FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.status IN "
        "('submitted','replied','interview','offer','rejected','withdrawn','expired') AND a.submitted_at <> ''"
    ))
    submitted = len(submitted_rows)
    rep = sum(1 for a in submitted_rows if a.get("hr_replied_at"))
    interviews = sum(1 for a in submitted_rows if a.get("status") in ("interview", "offer"))
    # G5 duplicate rate
    groups = {}
    for a in submitted_rows:
        groups[a["dedup_key"]] = groups.get(a["dedup_key"], 0) + 1
    dups = sum(c - 1 for c in groups.values() if c > 1)
    g5 = _pct(dups, submitted) if submitted else 0.0
    # G7 ledger coverage: 所有已提交投递均可追溯（有 job、submitted_at、tool、channel）
    covered = sum(1 for a in submitted_rows if a.get("submitted_at") and a.get("tool") and a.get("channel"))
    g7 = _pct(covered, submitted) if submitted else 100.0
    # G6 risk events
    risk_count = conn.execute("SELECT COUNT(*) AS c FROM events WHERE type IN ('limit_hit','captcha','ban_suspected')").fetchone()["c"]
    event_count = conn.execute("SELECT COUNT(*) AS c FROM events").fetchone()["c"]
    # G9 optimization closure
    closure = optimizations.closure(conn)
    # G8 sync consistency
    verd = scoring.profile_version()
    sync_rows = db.dicts(conn.execute("SELECT * FROM sync_log ORDER BY id DESC LIMIT 100"))
    last_by_target = {}
    for row in sync_rows:
        tgt = row.get("target") or "unknown"
        if tgt not in last_by_target:
            last_by_target[tgt] = row
    targets = ("form-pilot", "get_jobs", "resume")
    incons = []
    for tgt in targets:
        row = last_by_target.get(tgt)
        if row is None or row.get("status") != "成功":
            incons.append(tgt)
        elif row.get("profile_version") not in (verd, "dry-run"):
            incons.append(tgt)
    # deadlines
    dl = conn.execute("SELECT COUNT(*) AS c FROM dedlines WHERE status = 'open'").fetchone()["c"]
    dl_over = conn.execute("SELECT COUNT(*) AS c FROM dedlines WHERE status = 'open' AND dedline_date < ?", (utils.now_iso()[:10],)).fetchone()["c"]
    fill = filed_logs_summary(conn)
    state = risk.risk_state(conn)
    return {
        "generated_at": utils.now_iso(),
        "profile_version": verd,
        "jobs": {"total": total_jobs, "by_status": job_counts},
        "applications": {"total": total_apps, "by_status": apps_by_status, "submitted": submitted,
                          "replied": rep, "interviews": interviews},
        "G1": {"value": fill["avg_minutes"], "target": 5, "unit": "分钟/份", "on_target": None if fill["avg_minutes"] is None else fill["avg_minutes"] <= 5},
        "G2": {"value": fill["field_accuracy"], "target": 95, "unit": "%", "on_target": None if fill["field_accuracy"] is None else fill["field_accuracy"] >= 95},
        "G3": {"value": None, "target": 20, "unit": "秒/次", "note": "来自 get_jobs 运行日志（未接入时显示 N/A）"},
        "G4": {"value": _pct(rep, submitted), "target": None, "unit": "%", "note": "不低于纯手动基线；需自行录入手动基线对比"},
        "G5": {"value": g5, "target": 0, "unit": "%", "on_target": g5 == 0, "duplicates": dups},
        "G6": {"value": risk_count, "target": 0, "unit": "次", "on_target": risk_count == 0, "all_events": event_count},
        "G7": {"value": g7, "target": 100, "unit": "%", "on_target": g7 == 100.0},
        "G8": {"value": len(incons), "target": 0, "unit": "个目标不一致", "on_target": len(incons) == 0, "incons": incons,
               "targets": list(targets), "last_by_target": last_by_target},
        "G9": {"value": closure["rate"], "target": 80, "unit": "%", "on_target": closure["on_target"], "total": closure["total"], "closed": closure["closed"]},
        "fill": fill,
        "risk": state,
        "deadlines": {"open": dl, "overdued": dl_over},
        "optimizations": closure,
    }
