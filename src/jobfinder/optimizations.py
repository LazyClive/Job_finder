"""M6 优化台账（PRD §5 M6 / §7.7）。"""
from . import db, errors, utils

COCLUSIONS = ("保留", "回滚", "继续观察")
EDETABLE = "phenomenon, hypothesis, change_desc, change_target, effective_date, result, conclusion"


def list_opts(conn):
    return db.dicts(conn.execute("SELECT * FROM optimizations ORDER BY id DESC"))


def get_opt(conn, opt_id):
    row = conn.execute("SELECT * FROM optimizations WHERE id = ?", (int(opt_id),)).fetchone()
    if row is None:
        raise errors.NotFoundError("优化项不存在：{0}".format(opt_id))
    return dict(row)


def _check(data):
    if data.get("conclusion") and data["conclusion"] not in COCLUSIONS:
        raise errors.JobFinderError("conclusion 只能是：保留 / 回滚 / 继续观察")


def create_opt(conn, data, now=None):
    data = dict(data or {})
    pheno = str(data.get("phenomenon") or data.get("phenomenon") or "").strip()
    if not pheno:
        raise errors.JobFinderError("现象 phenomenon 必填，并且必须带数据（例如：猎聘投递 40 个，回复 1 个）")
    data["phenomenon"] = pheno
    _check(data)
    cur = conn.execute(
        "INSERT INTO optimizations (phenomenon, hypothesis, change_desc, change_target, effective_date, result, conclusion, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (pheno, data.get("hypothesis", "") or "", data.get("change_desc", "") or "",
         data.get("change_target", "") or "", data.get("effective_date", "") or "",
         data.get("result", "") or "", data.get("conclusion", "") or "", data.get("created_at") or now or utils.now_iso()),
    )
    new_id = cur.lastrowid if cur.lastrowid is not None else conn.execute("SELECT last_insert_rowid() AS x").fetchone()["x"]
    conn.commit()
    return get_opt(conn, new_id)


def update_opt(conn, opt_id, fields):
    get_opt(conn, opt_id)
    fields = dict(fields or {})
    _check(fields)
    allow = ("phenomenon", "hypothesis", "change_desc", "change_target", "effective_date", "result", "conclusion")
    sets = []
    args = []
    for col in allow:
        if col in fields and fields[col] is not None:
            sets.append(col + " = ?")
            args.append(str(fields[col]))
    if sets:
        args.append(int(opt_id))
        conn.execute("UPDATE optimizations SET " + ", ".join(sets) + " WHERE id = ?", args)
        conn.commit()
    return get_opt(conn, opt_id)


def closure(conn):
    total = conn.execute("SELECT COUNT(*) AS c FROM optimizations").fetchone()["c"]
    closed = conn.execute(
        "SELECT COUNT(*) AS c FROM optimizations WHERE conclusion IN ('保留','回滚','继续观察')"
    ).fetchone()["c"]
    rate = None if not total else round(100.0 * closed / total, 1)
    return {"total": total, "closed": closed, "rate": rate, "target": 80, "on_target": None if rate is None else rate >= 80}
