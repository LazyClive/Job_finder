"""M5 投递台账与状态机（PRD v0.2 §5 M5 / §7.2）。

状态名、字段名照 PRD：new → matched → confirmed → submitted → rep lied → interview → offer
终态：offer / rejected / with_drawn / expir ed 等。
"""
import os

from . import db, errors, utils

# 渠道 / 工具（PRD §7.2 字段取值）
CHANNELS = ("main", "supplement", "experiment", "manual")
TOOLS = ("form-pilot", "get_jobs", "jobs_autoDeliver", "manual")
STATUSES = (
    "new", "matched", "confirmed", "submitted", "replied", "interview", "offer",
    "rejected", "withdrawn", "expired",
)
IN_PROGRESS = ("matched", "confirmed", "submitted", "replied", "interview", "offer")
FINAL_STATGS = ("rejected", "withdrawn", "expired")

ALLOWED = {
    "new": ("matched", "withdrawn"),
    "matched": ("confirmed", "withdrawn", "expired"),
    "confirmed": ("submitted", "withdrawn", "expired"),
    "submitted": ("replied", "rejected", "expired", "withdrawn"),
    "replied": ("interview", "offer", "rejected", "withdrawn", "expired"),
    "interview": ("offer", "rejected", "withdrawn", "expired"),
    "offer": (),
    "rejected": (),
    "withdrawn": (),
    "expired": (),
}

DEFAULT_TOOL = {
    "main": "form-pilot",
    "supplement": "get_jobs",
    "experiment": "jobs_autoDeliver",
    "manual": "manual",
}

EDETABLE = (
    "job_id, channel, tool, resum_version, greting_text, submitted_at, submitted_by, "
    "hr_replied_at, status, next_action, next_action_due, notes"
)


def _now(now=None):
    return now or utils.now_iso()


def get_app(conn, app_id):
    row = conn.execute(
        "SELECT a.*, j.company,j.title,j.city,j.source_platform,j.job_url,j.salary_range,j.match_score "
        "FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.id = ?", (int(app_id),)
    ).fetchone()
    if row is None:
        raise errors.NotFoundError("投递记录不存在：{0}".format(app_id))
    return dict(row)


def list_apps(conn, status=None, channel=None):
    sql = (
        "SELECT a.*, j.company,j.title,j.city,j.source_platform,j.job_url,j.salary_range,j.match_score "
        "FROM applications a JOIN jobs j ON j.id = a.job_id"
    )
    args = []
    where = []
    if status:
        where.append("a.status = ?")
        args.append(status)
    if channel:
        where.append("a.channel = ?")
        args.append(channel)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY " + "a.id DESC"
    return db.dicts(conn.execute(sql, args))


def ensure_duplicate_blocked(conn, job_id, channel):
    """G5=0%：同岗位同渠道由唯一索引拦截；跨渠道同岗由 dedup_key 拦截。"""
    job = conn.execute("SELECT id, dedup_key FROM jobs WHERE id = ?", (int(job_id),)).fetchone()
    if job is None:
        raise errors.NotFoundError("岗位不存在：{0}".format(job_id))
    same = conn.execute(
        "SELECT a.id,a.job_id,a.channel,a.status FROM applications a JOIN jobs j ON j.id=a.job_id "
        "WHERE j.dedup_key = ? AND a.job_id <> ? ORDER BY a.id LIMIT 1",
        (job["dedup_key"], int(job_id)),
    ).fetchone()
    if same is not None:
        raise errors.ConflictError(
            "重复投递已拦截：同公司同岗同城已在岗位 #{0}（渠道 {1}，记录 #{2}）有投递记录".format(
                same["job_id"], same["channel"], same["id"]
            )
        )
    same2 = conn.execute(
        "SELECT id, channel FROM applications WHERE job_id = ? ORDER BY id LIMIT 1", (int(job_id),)
    ).fetchone()
    if same2 is not None:
        # 唯一索引只按 (job_id, channel)。为达成 G5「同岗位跨渠道只投一次」，这里显式拦截其他渠道。
        raise errors.ConflictError(
            "重复投递已拦截：岗位 #{0} 已有投递记录 #{1}（渠道 {2}），同岗位只投一次".format(
                job_id, same2["id"], same2["channel"]
            )
        )


def create_app(conn, job_id, channel="main", tool=None, **fields):
    if channel not in CHANNELS:
        raise errors.JobFinderError("channel 必须是 {0} 之一".format("/".join(CHANNELS)))
    tool = tool or DEFAULT_TOOL.get(channel, "manual")
    if tool not in TOOLS:
        raise errors.JobFinderError("tool 必须是 {0} 之一".format("/".join(TOOLS)))
    status = fields.get("status") or "new"
    if status not in STATUSES:
        raise errors.JobFinderError("未知状态：" + str(status))
    ensure_duplicate_blocked(conn, job_id, channel)
    next_action = fields.get("next_action", "") or ""
    next_action_due = fields.get("next_action_due", "") or ""
    if status in IN_PROGRESS and (not next_action.strip() or not next_action_due.strip()):
        raise errors.RuleError("进行中的投递记录必须填写 next_action 与 next_action_due（PRD M5）")
    now = _now(fields.get("now"))
    submitted_at = fields.get("submitted_at") or (now if status in ("submitted", "replied", "interview", "offer") else "")
    submitted_by = fields.get("submitted_by") or ""
    if status in ("submitted", "replied", "interview", "offer") and not submitted_by:
        submitted_by = "human"
    if channel == "main" and status in ("submitted", "replied", "interview", "offer") and submitted_by != "human":
        raise errors.RuleError("主渠道网申只填不提交：form-pilot 填表后必须人工提交（submitted_by=human）")
    cur = conn.execute(
        "INSERT INTO applications (job_id, channel, tool, resum_version, greting_text, submitted_at, submitted_by, "
        "hr_replied_at, status, next_action, next_action_due, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            int(job_id), channel, tool, fields.get("resum_version", "") or "", fields.get("greting_text", "") or "",
            submitted_at, submitted_by, fields.get("hr_replied_at", "") or "", status,
            next_action, next_action_due, fields.get("notes", "") or "",
        ),
    )
    new_id = cur.lastrowid if cur.lastrowid is not None else conn.execute("SELECT last_insert_rowid() AS x").fetchone()["x"]
    conn.commit()
    return get_app(conn, new_id)


def transition(conn, app_id, to_status, fields=None, now=None):
    fields = dict(fields or {})
    if to_status not in STATUSES:
        raise errors.JobFinderError("未知状态：" + str(to_status))
    app = get_app(conn, app_id)
    cur = app["status"]
    if to_status == cur:
        raise errors.RuleError("状态已经是 " + cur)
    if to_status not in ALLOWED.get(cur, ()):
        raise errors.RuleError("不允许状态流转：{0} → {1}".format(cur, to_status))
    now = _now(now or fields.get("now"))
    fields.pop("now", None)
    next_action = fields.get("next_action", app["next_action"]) or ""
    next_action_due = fields.get("next_action_due", app["next_action_due"]) or ""
    if to_status in IN_PROGRESS and (not next_action.strip() or not next_action_due.strip()):
        raise errors.RuleError("状态 {0} 属于进行中：必须填写 next_action 与 next_action_due".format(to_status))
    submitted_by = fields.get("submitted_by", app["submitted_by"]) or ""
    if to_status == "submitted":
        if not submitted_by:
            submitted_by = "human"
        if app["channel"] == "main" and submitted_by != "human":
            raise errors.RuleError("主渠道网申只填不提交：submitted_by 必须为 human")
        if not fields.get("submitted_at") and not app["submitted_at"]:
            fields["submitted_at"] = now
        fields["submitted_by"] = submitted_by
    if to_status == "replied" and not fields.get("hr_replied_at") and not app["hr_replied_at"]:
        fields["hr_replied_at"] = now
    if to_status in ("interview", "offer", "replied") and submitted_by and app["channel"] != "main":
        fields["submitted_by"] = submitted_by
    allow_cols = (
        "resum_version", "greting_text", "submitted_at", "submitted_by", "hr_replied_at",
        "next_action", "next_action_due", "notes", "tool",
    )
    sets = []
    args = []
    for col in allow_cols:
        if col in fields and fields[col] is not None:
            sets.append(col + " = ?")
            args.append(fields[col])
    sets.append("status = ?")
    args.append(to_status)
    args.append(int(app_id))
    conn.execute("UPDATE applications SET " + ", ".join(sets) + " WHERE id = ?", args)
    conn.commit()
    return get_app(conn, app_id)


def update_fields(conn, app_id, fields):
    """只更新可编辑字段，状态流转走 transition。"""
    app = get_app(conn, app_id)
    fields = dict(fields or {})
    status = fields.pop("status", None)
    allow_cols = (
        "resum_version", "greting_text", "submitted_at", "submitted_by", "hr_replied_at",
        "next_action", "next_action_due", "notes", "tool",
    )
    sets = []
    args = []
    for col in allow_cols:
        if col in fields and fields[col] is not None:
            sets.append(col + " = ?")
            args.append(fields[col])
    if sets:
        args.append(int(app_id))
        conn.execute("UPDATE applications SET " + ", ".join(sets) + " WHERE id = ?", args)
        conn.commit()
    if status and status != app["status"]:
        return transition(conn, app_id, status, fields)
    return get_app(conn, app_id)
