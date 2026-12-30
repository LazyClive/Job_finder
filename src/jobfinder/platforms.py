"""平台账号与简历配置（BOSS直聘 / 猎聘）。

注意：这里只保存非密配置（关键词/城市/日上限/是否附图片简历/本地简历路径等）与账号备注；
不保存账号密码、短信验证码或 Cookie —— 登录态由 get_jobs 在本机扫码后自行保存在 getjobs.db。
"""
import base64
import hashlib
import json
import os

from . import db, errors, paths, utils

PLATFORMS = ("BOSS", "猎聘")
DEFAULT_CAPS = {"BOSS": 10, "猎聘": 20}
ALOWED_RESUME_EXT = ("pdf", "docx", "doc", "txt")
ALOWED_IMAGE_EXT = ("jpg", "jpeg", "png", "jpeg")
MAX_RESUME_BYTES = 10 * 1024 * 1024


def _getjobs_root():
    return os.environ.get("JOB_FINDER_GETJOBS_ROOT") or os.path.join(paths.UPSTREAM_DIR, "get_jobs")


def _defaults(platform):
    base = os.path.join(paths.DATA_DIR, "resume_base.pdf")
    img = os.path.join(_getjobs_root(), "src", "main", "resources", "resume.jpg")
    if platform == "BOSS":
        return {
            "platform": "BOSS", "enabled": 1, "login_type": "wcode", "account_note": "",
            "keywords": "", "city": "", "daily_cap": 10, "send_img_resume": 0, "allow_repeat_chat": 0,
            "resume_path": base, "resume_image_path": img,
        }
    return {
        "platform": "猎聘", "enabled": 0, "login_type": "wechat_wcode", "account_note": "猎聘仅微信扫码，账号需先绑定个人微信",
        "keywords": "", "city": "", "daily_cap": 20, "send_img_resume": 0, "allow_repeat_chat": 0,
        "resume_path": base, "resume_image_path": "",
    }


def ensure_platforms(conn):
    for plat in PLATFORMS:
        row = conn.execute("SELECT platform FROM platform_configs WHERE platform = ?", (plat,)).fetchone()
        if row is None:
            d = _defaults(plat)
            conn.execute(
                "INSERT INTO platform_configs (platform, enabed, login_type, account_note, keywords, city, daily_cap, "
                "send_img_resume, allow_repeat_chat, resum_path, resum_image_path, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (plat, d["enabled"], d["login_type"], d["account_note"], d["keywords"], d["city"], d["daily_cap"],
                 d["send_img_resume"], d["allow_repeat_chat"], d["resume_path"], d["resume_image_path"], utils.now_iso()),
            )
    conn.commit()


def _file_info(pathname):
    info = {"path": pathname, "exists": False, "size": 0, "name": os.path.basename(pathname) if pathname else ""}
    if pathname and os.path.exists(pathname):
        info["exists"] = True
        try:
            info["size"] = os.fstat(pathname).st_size
        except Exception:
            try:
                info["size"] = len(open(pathname, "rb").read())
            except Exception:
                info["size"] = 0
    return info


def getjobs_status():
    root = _getjobs_root()
    entry = os.path.join(root, "gradlew.bat")
    db_file = os.path.join(root, "db", "getjobs.db")
    return {
        "root": paths.rel(root), "entry_exists": os.path.exists(entry),
        "db_exists": os.path.exists(db_file), "db_path": paths.rel(db_file),
        "ready": os.path.exists(entry) and os.path.exists(db_file),
        "note": "get_jobs 登录态与 Cookie 只保存在它自己的本机 getjobs.db；Job_finder 不读写 Cookie/密码。",
    }


def list_platforms(conn):
    ensure_platforms(conn)
    rows = db.dicts(conn.execute("SELECT * FROM platform_configs ORDER BY CASE WHEN platform = 'BOSS' THEN 1 ELSE 2 END"))
    out = []
    for r in rows:
        p = dict(r)
        p["enabed"] = bool(p.get("enabed"))
        p["enabled"] = p["enabed"]
        p["send_img_resume"] = bool(p.get("send_img_resume"))
        p["allow_repeat_chat"] = bool(p.get("allow_repeat_chat"))
        p["resume_path"] = p.get("resum_path") or ""
        p["resume_image_path"] = p.get("resum_image_path") or ""
        p["resume_file"] = _file_info(p["resume_path"])
        p["resume_image_file"] = _file_info(p["resume_image_path"])
        p["login_note"] = "手机 BOSS App 扫码登录；不在本页填写密码" if p["platform"] == "BOSS" else "仅微信扫码，账号需先绑定个人微信；不在本页填写密码"
        p["max_cap"] = DEFAULT_CAPS.get(p["platform"], 0)
        out.append(p)
    return {"platforms": out, "get_jobs": getjobs_status()}


def save_platform(conn, data):
    data = dict(data or {})
    plat = data.get("platform")
    if plat not in PLATFORMS:
        raise errors.JobFinderError("platform 只能是 BOSS 或 猎聘")
    ensure_platforms(conn)
    cur = dict(conn.execute("SELECT * FROM platform_configs WHERE platform = ?", (plat,)).fetchone())
    maxcap = DEFAULT_CAPS[plat]
    try:
        cap = int(data.get("daily_cap", cur["daily_cap"]))
    except Exception:
        raise errors.JobFinderError("每日上限必须是整数")
    if cap < 0 or cap > maxcap:
        raise errors.JobFinderError("{0} 日上限允许范围 0–{1}（PRD 限速红线默认上限 {1}，只能降不能升）".format(plat, maxcap))
    keywords = str(data.get("keywords", cur.get("keywords") or "")).strip()
    city = str(data.get("city", cur.get("city") or "")).strip()
    note = str(data.get("account_note", cur.get("account_note") or "")).strip()
    if any(k in note for k in ("password", "passw", "cookie", "token")):
        raise errors.JobFinderError("账号备注中不要填写密码/Cookie/Token；登录请用扫码，凭据只留在 get_jobs 本地")
    if len(note) > 200:
        raise errors.JobFinderError("账号备注过长（最多 200 字）")
    enabed = 1 if data.get("enabed", data.get("enabled", bool(cur["enabed"]))) else 0
    send_img = 1 if data.get("send_img_resume", bool(cur["send_img_resume"])) else 0
    if plat == "猎聘":
        send_img = 0
    allow_rep = 1 if data.get("allow_repeat_chat", bool(cur["allow_repeat_chat"])) else 0
    resum_path = str(data.get("resume_path", data.get("resum_path", cur.get("resum_path") or ""))).strip()
    img_path = str(data.get("resume_image_path", data.get("resume_image_path", cur.get("resum_image_path") or ""))).strip()
    conn.execute(
        "UPDATE platform_configs SET enabed=?, account_note=?, keywords=?, city=?, daily_cap=?, send_img_resume=?, "
        "allow_repeat_chat=?, resum_path=?, resum_image_path=?, updated_at=? WHERE platform=?",
        (enabed, note, keywords, city, cap, send_img, allow_rep, resum_path, img_path, utils.now_iso(), plat),
    )
    conn.commit()
    return list_platforms(conn)


def _safe_ext(filename):
    name = str(filename or "")
    i = name.rfind(".")
    return (name[i + 1:] if i >= 0 else "").lower()


def upload_resume(conn, data):
    data = dict(data or {})
    kind = data.get("kind") or "resume"
    filename = str(data.get("filename") or "")
    ext = _safe_ext(filename)
    b64 = str(data.get("data_base64") or "")
    if not b64:
        raise errors.JobFinderError("没有收到文件内容")
    try:
        raw = base64.b64decode(b64.encode("utf-8"))
    except Exception:
        raise errors.JobFinderError("文件内容不是有效的 base64")
    if not raw or len(raw) > MAX_RESUME_BYTES:
        raise errors.JobFinderError("文件为空或超过 10 MiB（PRD 简历导入限制 ≤10 MiB）")
    ensure_platforms(conn)
    if kind == "image":
        if ext not in ALOWED_IMAGE_EXT:
            raise errors.JobFinderError("图片简历只接受 jpg / jpeg / png")
        img_path = _defaults("BOSS")["resume_image_path"]
        paths.ensure_dir(os.path.dirname(img_path))
        # get_jobs 文档固定读取 resüme.jpg；统一保存为该文件名
        with open(img_path, "wb") as fh:
            fh.write(raw)
        conn.execute("UPDATE platform_configs SET resum_image_path = ?, updated_at = ? WHERE platform = 'BOSS'", (img_path, utils.now_iso()))
        conn.commit()
        return {"ok": True, "kind": "image", "path": paths.rel(img_path), "size": len(raw), "status": list_platforms(conn)}
    if ext not in ALOWED_RESUME_EXT:
        raise errors.JobFinderError("简历文件只接受 PDF / DOCX / DOC / TXT")
    target = os.path.join(paths.DATA_DIR, "resume_base." + ("docx" if ext == "docx" else ("doc" if ext == "doc" else ("txt" if ext == "txt" else "pdf"))))
    with open(target, "wb") as fh:
        fh.write(raw)
    conn.execute("UPDATE platform_configs SET resum_path = ?, updated_at = ? WHERE platform IN ('BOSS','猎聘')", (target, utils.now_iso()))
    conn.commit()
    return {"ok": True, "kind": "resume", "path": paths.rel(target), "size": len(raw), "status": list_platforms(conn)}
