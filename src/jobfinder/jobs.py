"""M1 岗位池 + M2 评分落库（PRD §5 M1/M2，§7.1/7.3）。"""
import csv
import io
import os
import re

from . import applications, db, errors, normalize, scoring, utils

REQUIRED = ("source_platform", "company", "title", "city", "job_url", "jd_text")
JOB_STATGS = ("new", "matched", "skipped", "blacklisted", "hard_rejected")

HEADER_ALIASES = {
    "source_platform": ("source_platform", "platform", "来源", "来源平台", "平台", "渠道"),
    "company": ("company", "公司", "公司名", "公司名称"),
    "title": ("title", "岗位", "职位", "岗位名", "岗位名称", "职位名称"),
    "city": ("city", "城市", "工作地点", "工作城市"),
    "salary_range": ("salary_range", "salary", "薪资", "薪资范围", "月薪"),
    "job_url": ("job_url", "url", "link", "链接", "岗位链接"),
    "jd_text": ("jd_text", "jd", "jd描述", "岗位描述", "职位描述", "职位详情"),
}


def _now(now=None):
    return now or utils.now_iso()


def _clean(payload):
    data = {}
    for key in REQUIRED + ("salary_range",):
        val = payload.get(key)
        data[key] = ("" if val is None else str(val)).strip()
    missing = [k for k in REQUIRED if not data[k]]
    if missing:
        raise errors.JobFinderError("入池岗位缺少必填字段：{0}（PRD M1：六字段 100% 具备）".format("、".join(missing)))
    return data


def get_job(conn, job_id):
    row = conn.execute(
        "SELECT j.*, (SELECT a.status FROM applications a WHERE a.job_id = j.id ORDER BY a.id LIMIT 1) AS app_status, "
        "(SELECT a.id FROM applications a WHERE a.job_id = j.id ORDER BY a.id LIMIT 1) AS app_id "
        "FROM jobs j WHERE j.id = ?", (int(job_id),)
    ).fetchone()
    if row is None:
        raise errors.NotFoundError("岗位不存在：{0}".format(job_id))
    item = dict(row)
    item["job_status"] = item.get("status")
    item["status"] = item.get("app_status") or item.get("status")
    return item


def list_jobs(conn, status=None, q=None):
    sql = (
        "SELECT j.*, (SELECT a.id FROM applications a WHERE a.job_id = j.id ORDER BY a.id LIMIT 1) AS app_id, "
        "(SELECT a.status FROM applications a WHERE a.job_id = j.id ORDER BY a.id LIMIT 1) AS app_status "
        "FROM jobs j"
    )
    where = []
    args = []
    if status:
        where.append("j.status = ?")
        args.append(status)
    if q:
        where.append("(j.company LIKE ? OR j.title LIKE ? OR j.jd_text LIKE ?)")
        pat = "%" + str(q) + "%"
        args += [pat, pat, pat]
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY j.match_score DESC, j.id DESC"
    rows = db.dicts(conn.execute(sql, args))
    for item in rows:
        item["job_status"] = item.get("status")
        item["status"] = item.get("app_status") or item.get("job_status")
    return rows


def _upsert_seen(conn, job, jd_hash, decision, now):
    conn.execute("DELETE FROM job_seen WHERE dedup_key = ?", (job["dedup_key"],))
    conn.execute(
        "INSERT INTO job_seen (dedup_key, company, title, city, jd_hash, first_seen_at, decision) VALUES (?,?,?,?,?,?,?)",
        (job["dedup_key"], job["company"], job["title"], job["city"], jd_hash, now, decision),
    )


def score_job(conn, job_id, now=None):
    """对已入池岗位跑 M2：黑名单/硬过滤/8 维打分，≥70 建 H1 待确认记录。"""
    now = _now(now)
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (int(job_id),)).fetchone()
    if row is None:
        raise errors.NotFoundError("岗位不存在：{0}".format(job_id))
    job = dict(row)
    profile = scoring.load_profile()
    cnf = scoring.load_weights()
    black = db.dicts(conn.execute("SELECT type, value, reason FROM blacklist"))
    res = scoring.evaluate(job, profile, black, None, cnf, None, now)
    status = "skipped"
    if res.get("blacklisted"):
        status = "blacklisted"
    elif res.get("hard_rejected"):
        status = "hard_rejected"
    elif res["decision"] == "apply":
        status = "matched"
    conn.execute(
        "UPDATE jobs SET match_score = ?, match_reason = ?, status = ?, jd_hash = ?, dedup_key = ? WHERE id = ?",
        (res["score"], res["reason"], status, job.get("jd_hash") or normalize.make_jd_hash(job["jd_text"]),
         job.get("dedup_key") or normalize.make_dedup_key(job["company"], job["title"], job["city"]), int(job_id)),
    )
    _upsert_seen(conn, job, job.get("jd_hash") or normalize.make_jd_hash(job["jd_text"]), res["decision"], now)
    conn.commit()
    if status == "matched":
        try:
            applications.create_app(
                conn, int(job_id), "main", "form-pilot", status="matched",
                next_action="H1 勾选确认是否投递（默认不勾选即不投）",
                next_action_due=utils.iso_from_ts(utils.parse_iso(now).timestamp() + 3 * 86400),
            )
        except errors.ConflictError:
            pass
    out = get_job(conn, job_id)
    out["scoring"] = {"score": res["score"], "reason": res["reason"], "dims": res.get("dims", {}),
                      "decision": res.get("decision"), "hark_rejected": res.get("hard_rejected")}
    out["hark_rejected"] = res.get("hard_rejected")
    return out


def add_job(conn, payload, now=None, auto_score=True):
    data = _clean(payload or {})
    now = _now(now)
    dedup = normalize.make_dedup_key(data["company"], data["title"], data["city"])
    jd_hash = normalize.make_jd_hash(data["jd_text"])
    existing = conn.execute(
        "SELECT id FROM jobs WHERE dedup_key = ? OR (jd_hash <> '' AND jd_hash = ?) ORDER BY id LIMIT 1",
        (dedup, jd_hash),
    ).fetchone()
    if existing is not None:
        out = get_job(conn, existing["id"])
        out["duplicate"] = True
        out["message"] = "跨平台/同平台重复岗位：同岗同城或 JD 指纹相同，只保留岗位 #{0}".format(existing["id"])
        return out
    cur = conn.execute(
        "INSERT INTO jobs (source_platform, company, title, city, salary_range, job_url, jd_text, jd_hash, dedup_key, "
        "match_score, match_reason, first_seen_at, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (data["source_platform"], data["company"], data["title"], data["city"], data["salary_range"], data["job_url"],
         data["jd_text"], jd_hash, dedup, 0, "", now, "new"),
    )
    new_id = cur.lastrowid if cur.lastrowid is not None else conn.execute("SELECT last_insert_rowid() AS x").fetchone()["x"]
    conn.commit()
    out = get_job(conn, new_id)
    out["duplicate"] = False
    if auto_score:
        out = score_job(conn, new_id, now)
        out["duplicate"] = False
    return out


def score_all(conn, now=None):
    now = _now(now)
    ids = [r["id"] for r in conn.execute("SELECT id FROM jobs ORDER BY id")]
    results = []
    for jid in ids:
        results.append(score_job(conn, jid, now))
    return results


def import_csv(conn, text, now=None):
    text = (text or "").lstrip("\ufeff").strip()
    if not text:
        raise errors.JobFinderError("CSV 内容为空")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    # 按别名把行转成规范键
    canon_for_head = {}
    for canonical, alases in HEADER_ALIASES.items():
        for head in headers:
            if str(head).strip().lower() in alases:
                canon_for_head[head] = canonical
    report = {"inserted": 0, "duplicate": 0, "matched": 0, "failed": 0, "errors": [], "items": []}
    for index, row in enumerate(reader, start=2):
        payload = {}
        for head, val in row.items():
            if head in canon_for_head:
                payload[canon_for_head[head]] = val
        try:
            item = add_job(conn, payload, now=now, auto_score=False)
            if item.get("duplicate"):
                report["duplicate"] += 1
                report["items"].append({"row": index, "result": "duplicate", "id": item["id"]})
                continue
            scored = score_job(conn, item["id"], now)
            report["inserted"] += 1
            if scored.get("job_status") == "matched":
                report["matched"] += 1
            report["items"].append({"row": index, "result": "inserted", "id": item["id"], "score": scored.get("match_score")})
        except Exception as err:
            report["failed"] += 1
            report["errors"].append({"row": index, "error": str(err)})
    return report
