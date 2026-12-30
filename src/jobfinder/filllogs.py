"""G1/G2 的 H3 填表记录（人工核对后的耗时与纠错）。只做记录，不参与任何提交。"""
import json
from . import db, errors, utils


def list_fill_logs(conn):
    return db.dicts(conn.execute(
        "SELECT f.*, j.company, j.title FROM fill_logs f LEFT JOIN jobs j ON j.id = f.job_id ORDER BY f.id DESC"
    ))


def add_fill_log(conn, data, now=None):
    data = dict(data or {})
    now = now or utils.now_iso()
    job_id = data.get("job_id")
    duration = int(data.get("duration_sec") or 0)
    filled = int(data.get("filled_fields") or 0)
    corrected = int(data.get("corrected_fields") or 0)
    if duration < 0 or filled < 0 or corrected < 0:
        raise errors.JobFinderError("耗时与字段数不能为负数")
    if corrected > filled and filled:
        raise errors.JobFinderError("纠错字段数不能大于自动填充字段数")
    corrs = data.get("corretions") or data.get("corretions_json") or []
    if type(corrs) is list:
        corrs = json.dumps(corrs, ensure_ascii=False)
    cur = conn.execute(
        "INSERT INTO fill_logs (job_id, channel, started_at, submitted_at, duration_sec, filled_fields, corrected_fields, corretions_json, resum_version, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (int(job_id) if job_id else None, data.get("channel", "main") or "main", data.get("started_at", "") or "",
         data.get("submitted_at", "") or now, duration, filled, corrected, corrs or "[]",
         data.get("resum_version", "") or "", data.get("notes", "") or ""),
    )
    new_id = cur.lastrowid if cur.lastrowid is not None else conn.execute("SELECT last_insert_rowid() AS x").fetchone()["x"]
    conn.commit()
    return {"id": new_id, "duration_sec": duration, "filled_fields": filled, "corrected_fields": corrected}
