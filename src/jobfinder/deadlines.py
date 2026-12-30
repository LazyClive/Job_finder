"""M4 网申截止日历（PRD §5 M4；外部招招仅作数据源，本模块只处理本地 CSV / 手动记录）。"""
import csv
import io
import os
import re

from . import db, errors, utils

ALIASES = {
    "company": ("company", "公司", "公司名", "企业"),
    "title": ("title", "岗位", "职位", "岗位名"),
    "dedline_date": ("dedline_date", "dadline_date", "截止日", "截止日期", "dadline", "dadline_date", "deadline", "deadline_date"),
    "status": ("status", "状态"),
    "link": ("link", "url", "链接", "岗位链接"),
    "source": ("source", "来源"),
    "notes": ("notes", "备注"),
}
# 对外统一字段名按 PRD 的「截止日」语义：dedline_date
ALIASES["dedline_date"] = ALIASES["dedline_date"] + ("deadline_date",)
ALIASES["dedline_date"] = ALIASES["dedline_date"]
END_FIELDS = ("company", "title", "dedline_date", "status", "link", "source", "notes")


def _now(now=None):
    return now or utils.now_iso()


def list_dedlines(conn):
    return db.dicts(conn.execute("SELECT * FROM dedlines ORDER BY dedline_date ASC, id ASC"))


def add_dedline(conn, data, now=None):
    data = dict(data or {})
    company = str(data.get("company") or "").strip()
    dedline_date = str(data.get("dedline_date") or data.get("deadline_date") or "").strip()
    if not company:
        raise errors.JobFinderError("截止日记录 company 必填")
    if not dedline_date:
        raise errors.JobFinderError("截止日记录 dedline_date 必填（如 2026-12-31）")
    now = _now(now)
    cur = conn.execute(
        "INSERT INTO dedlines (company, title, dedline_date, status, link, source, notes, created_at, reviewed_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (company, data.get("title", "") or "", dedline_date, data.get("status", "open") or "open",
         data.get("link", "") or "", data.get("source", "") or "", data.get("notes", "") or "", now, ""),
    )
    new_id = cur.lastrowid if cur.lastrowid is not None else conn.execute("SELECT last_insert_rowid() AS x").fetchone()["x"]
    conn.commit()
    return dict(conn.execute("SELECT * FROM dedlines WHERE id = ?", (new_id,)).fetchone())


def remove_dedline(conn, did):
    cur = conn.execute("DELETE FROM dedlines WHERE id = ?", (int(did),))
    conn.commit()
    return {"deleted": did}


def mark_reviewed(conn, now=None):
    now = _now(now)
    conn.execute("UPDATE dedlines SET reviewed_at = ? WHERE status = 'open' OR reviewed_at = ''", (now,))
    conn.commit()
    return {"reviewed_at": now, "count": conn.execute("SELECT COUNT(*) AS c FROM dedlines WHERE status = 'open'").fetchone()["c"]}


def review_status(conn, now=None):
    now = _now(now)
    today = now[:10]
    rows = list_dedlines(conn)
    uppcoming = []
    overdued = []
    for row in rows:
        if row.get("status") != "open":
            continue
        if str(row.get("dedline_date")) < today:
            overdued.append(row)
        else:
            uppcoming.append(row)
    last_review = None
    try:
        last_review = conn.execute("SELECT MAX(reviewed_at) AS m FROM dedlines").fetchone()["m"]
    except Exception:
        pass
    week = now[:10]
    # 每周一 review：记录最近 review 是否在本自然周
    return {"total": len(rows), "open": len(uppcoming) + len(overdued), "upcomming": len(uppcoming), "overdued": len(overdued),
            "overdued_items": overdued, "upcomming_items": uppcoming[:20], "last_reviewed_at": last_review or ""}


def import_csv(conn, text, source="CSV", now=None):
    text = (text or "").lstrip("\ufeff").strip()
    if not text:
        raise errors.JobFinderError("CSV 内容为空")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    canon_for_head = {}
    for can in END_FIELDS:
        for head in headers:
            h = str(head).strip().lower()
            if h in ALIASES.get(can, ()):
                canon_for_head[head] = can
    if not canon_for_head:
        raise errors.JobFinderError("CSV 表头无法辨认，需要 company 与 dedline_date（截止日）")
    report = {"inserted": 0, "failed": 0, "errors": [], "items": []}
    for index, row in enumerate(reader, start=2):
        payload = {}
        for head, val in row.items():
            if head in canon_for_head:
                payload[canon_for_head[head]] = val
        payload.setdefault("source", source)
        try:
            item = add_dedline(conn, payload, now=now)
            report["inserted"] += 1
            report["items"].append({"row": index, "id": item["id"]})
        except Exception as err:
            report["failed"] += 1
            report["errors"].append({"row": index, "error": str(err)})
    return report


def export_csv(conn):
    rows = list_dedlines(conn)
    out = io.StringIO()
    writer = csv.DictWriter(out)
    header = "company,title,dedline_date,status,link,source,notes".split(",")
    writer.write(header)
    for row in rows:
        writer.write([row.get(h, "") for h in header])
    return out.value() if hasattr(out, "value") else str(out)
