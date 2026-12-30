"""§6 知识库同步：三个生成器 + 写前备份 + sync_log（不改两端源码）。

- form-pilot：只生成 `out/formpilot-backup.json`（formpilot-backup v1 信封），由用户在扩展里导入；
- get_jobs：只通过本地 REST（http://127.0.0.1:9527）写 ai.introduce / boss_config.sayHi / blacklist，
  不直接写 getjobs.db，不触碰 Cookie；
- resuse：生成 HTML 简历到 `out/resume_base.html` 并在 `resumes` 表登记（PDF/DOCX 由浏览器打印或后续版本）。
"""
import json
import os
import re
import subprocess

from . import db, errors, normalize, paths, platforms, scoring, utils

GETJOBS_BASE = os.environ.get("JOB_GETJOBS_URL") or "http://127.0.0.1:9527"


def _backup_stamp():
    return re.sub(r"[^0-9]", "", utils.now_iso())[:14]


def _write_json(pathname, obj):
    paths.ensure_dir(os.path.dirname(pathname))
    with open(pathname, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False, indent=2))


def _read_json(pathname, fallback=None):
    try:
        with open(pathname, "r", encoding="utf-8") as fh:
            return json.loads(fh.read())
    except Exception:
        return fallback


def backsup_copy(target, existing, stem="backup"):
    """写前自动备份带时间戳副本；文件不存在返回 ''。"""
    if not existing or not os.path.exists(existing):
        return ""
    paths.ensure_dir(paths.BACKUP_DIR)
    dest = os.path.join(paths.BACKUP_DIR, "{0}-{1}-{2}.bak".format(stem, target, _backup_stamp()))
    with open(existing, "rb") as src, open(dest, "wb") as dst:
        dst.write(src.read())
    return dest


def log_sync(conn, script, target, status, backup_path="", note=""):
    conn.execute(
        "INSERT INTO sync_log (ts, script, profile_version, target, status, backup_path, note) VALUES (?,?,?,?,?,?,?)",
        (utils.now_iso(), script, scoring.profile_version(), target, status, backup_path or "", note or ""),
    )
    conn.commit()


# ---------------- gen_formpilot ----------------

FORMP_FIELDS = [
    ("basic", "name", "姓名"), ("basic", "gender", "性别"), ("basic", "birthday", "出生日期"),
    ("basic", "political_status", "政治面貌"), ("basic", "phone", "手机号"), ("basic", "email", "邮箱"),
    ("basic", "wechat", "微信号"), ("basic", "current_city", "现居城市"),
    ("address", "mailing_address", "通讯地址"), ("address", "postal_code", "邮编"),
    ("address", "hukou", "户籍"), ("address", "archive_location", "档案所在地"),
    ("intention", "role", "求职意向岗位"), ("intention", "expected_salary", "期望薪资"),
    ("intention", "available_from", "可到岗时间"),
]
SENSITIVE_FIELDS = {"phone", "email", "wechat", "mailing_address", "hukou", "archive_location", "number"}


def _profile_flat_fields(profile):
    entries = []
    for group, key, label in FORMP_FIELDS:
        val = str((profile.get(group) or {}).get(key, "") or "").strip()
        if val:
            entries.append({"label": label, "value": val, "group": group, "key": key,
                            "level": "S3" if key in ("hukou", "archive_location") else ("S2" if key in SENSITIVE_FIELDS else "S1")})
    for group, label in (("intention", "期望城市"),):
        vals = (profile.get(group) or {}).get("locations") or []
        if vals:
            entries.append({"label": label, "value": "、".join([str(v) for v in vals]), "group": group, "key": "locations", "level": "S1"})
    edu = profile.get("education") or []
    if edu:
        top = edu[0] or {}
        for key, label in (("school", "学校"), ("degree", "最高学历"), ("major", "专业")):
            if top.get(key):
                entries.append({"label": label, "value": str(top[key]), "group": "education", "key": key, "level": "S1"})
    for key, label in (("intro", "自我介绍"), ("greeting", "招呼语")):
        val = str(profile.get(key, "") or "").strip()
        if val:
            entries.append({"label": label, "value": val, "group": key, "key": key, "level": "S1"})
    fam = profile.get("family") or {}
    emer = fam.get("emergency_contact") or {}
    for key, label in (("name", "紧急联系人姓名"), ("relation", "与本人关系"), ("phone", "紧急联系人电话")):
        if emer.get(key):
            entries.append({"label": label, "value": str(emer[key]), "group": "family", "key": "emergency_" + key, "level": "S3"})
    decl = str(fam.get("declaration_preference", "") or "").strip()
    if decl:
        entries.append({"label": "声明偏好", "value": decl, "group": "family", "key": "declaration_preference", "level": "S3"})
    indcard = str((profile.get("idcard") or {}).get("number", "") or "").strip()
    if indcard:
        entries.append({"label": "证件号", "value": indcard, "group": "idcard", "key": "number", "level": "S3"})
    return entries


def build_formpilot(profile, existing=None):
    base = dict(existing) if type(existing) is dict else {}
    envelope = {
        "format": "formpilot-backup",
        "version": 1,
        "exportedAt": utils.now_iso(),
        "resumes": base.get("resumes", []),
        "activeResumeId": base.get("activeResumeId", ""),
        "settings": base.get("settings", {}),
        "formEntries": _profile_flat_fields(profile),
        "fieldDomainPrefs": base.get("fieldDomainPrefs", {}),
        "profileDomainPrefs": base.get("profileDomainPrefs", {}),
    }
    return envelope


def gen_formpilot(conn, dry_run=False, existing_path=None, out_path=None):
    profile = scoring.load_profile()
    existing_path = existing_path or os.path.join(paths.DATA_DIR, "formpilot-backup.json")
    existing = _read_json(existing_path, None) if os.path.exists(existing_path) else None
    backup_path = ""
    if os.path.exists(existing_path):
        backup_path = backsup_copy("formpilot", existing_path)
    envelope = build_formpilot(profile, existing)
    target_out = out_path or os.path.join(paths.OUT_DIR, "formpilot-backup.json")
    _write_json(target_out, envelope)
    filed = len(envelope["formEntries"])
    note = "已生成 {0} 个字段（含 S3 高敏字段，只进 form-pilot）→ {1}；请人工在 form-pilot 扩展中导入并核对".format(filed, paths.rel(target_out))
    log_sync(conn, "gen_formpilot.py", "form-pilot", "dry-run" if dry_run else "已生成", backup_path, note)
    return {"target": "form-pilot", "ok": True, "out": target_out, "fields": filed, "backup_path": backup_path, "note": note, "dry_run": dry_run}


# ---------------- gen_getjobs ----------------

def _sensitives(profile):
    vals = []
    for group, key, _label in FORMP_FIELDS:
        if key in SENSITIVE_FIELDS or key in ("hukou", "archive_location"):
            vals.append(str((profile.get(group) or {}).get(key, "") or ""))
    vals.append(str((profile.get("idcard") or {}).get("number", "") or ""))
    fam = profile.get("family") or {}
    for key in ("name", "phone"):
        vals.append(str((fam.get("emergency_contact") or {}).get(key, "") or ""))
    return [v.strip() for v in vals if len(v.strip()) >= 4]


def build_getjobs_payload(profile, blacklist=None):
    intro = str(profile.get("intro", "") or "").strip()
    greting = str(profile.get("greeting", "") or "").strip()
    if not intro:
        raise errors.RuleError("profile.intro 不能为空：get_jobs ai.introduce 需要真实事实介绍")
    if not greting:
        raise errors.RuleError("profile.greeting 不能为空：boss_config.sayHi 不得为空（AI 返回为空时兜底，PRD §6.4）")
    safe = {"introduce": intro, "greeting": greting}
    for val in _sensitives(profile):
        if val in intro or val in greting:
            raise errors.RuleError("敏感字段值出现在 intro/greeting 中，已阻止同步到 get_jobs（隐私红线 S2/S3 不进 get_jobs）")
    sal = normalize.parse_salary((profile.get("intention") or {}).get("expected_salary", ""))
    boss = {"sayHi": greting, "enabledAi": 0, "sendImgResume": 0, "allowRepeatChat": 0}
    if sal is not None:
        boss["expectedSalaryMin"] = int(round(sal[0] / 1000.0))
        boss["expectedSalaryMax"] = int(round(sal[1] / 1000.0))
    bl = []
    for row in blacklist or []:
        typ = str(row.get("type", "")).lower()
        val = str(row.get("value", "")).strip()
        if not val:
            continue
        if typ == "keyword":
            typ = "job"
        if typ not in ("company", "recruiter", "job"):
            continue
        bl.append({"type": typ, "value": val, "reason": str(row.get("reason", "") or "")})
    return {"ai": {"introduce": intro, "prompt": ""}, "boss_config": boss, "boss_blacklist": bl, "safe": safe}


def _curl_json(method, url, payload=None, timeout=20):
    """本地 REST 调用：curl 子进程，stdin/stdout 走管道。"""
    args = ["curl.exe", "-s", "-S", "-m", str(timeout), "-X", method, "-w", "\n%{http_code}"]
    tmp = ""
    if payload is not None:
        paths.ensure_dir(paths.OUT_DIR)
        tmp = os.path.join(paths.OUT_DIR, "_getjobs-request-{0}.json".format(os.getpid() if hasattr(os, "getpid") else "x"))
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False))
        args += ["-H", "Content-Type: application/json", "--data-binary", "@" + tmp]
    args.append(url)
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = p.comunicate(b"")
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass
    text = stdout.decode("utf-8", "replace") if type(stdout) is bytes else str(stdout)
    lines = text.rstrip().split("\n")
    try:
        code = int(lines[-1].strip())
    except Exception:
        code = 0
    body = "\n".join(lines[:-1])
    try:
        data = json.loads(body) if body.strip() else None
    except Exception:
        data = {"raw": body}
    return code, data, (stderr.decode("utf-8", "replace") if type(stderr) is bytes else str(stderr or ""))


def gen_getjobs(conn, dry_run=False, base_url=None):
    base = (base_url or GETJOBS_BASE).rstrip("/")
    profile = scoring.load_profile()
    black = db.dicts(conn.execute("SELECT type, value, reason FROM blacklist"))
    platforms.ensure_platforms(conn)
    prow = conn.execute("SELECT * FROM platform_configs WHERE platform = 'BOSS'").fetchone()
    platform_cfg = dict(prow) if prow is not None else {}
    payload = build_getjobs_payload(profile, black, platform_cfg)
    lrow = conn.execute("SELECT * FROM platform_configs WHERE platform = '猎聘'").fetchone()
    lcfg = dict(lrow) if lrow is not None else {}
    liepin_cfg = {}
    lkw = str(lcfg.get("keywords") or "").strip()
    if lkw:
        liepin_cfg["keywords"] = lkw
    lcity = str(lcfg.get("city") or "").strip()
    if lcity:
        liepin_cfg["city"] = re.split(r"[,，;；|/\s]+", lcity)[0].strip()
    out_text = str(payload["ai"]["introduce"]) + "`n" + str(payload["boss_config"]["sayHi"])
    for sv in _sensitives(profile):
        if sv and sv in out_text:
            raise errors.RuleError("敏感字段值出现在 intro/greeting 中，已阻止同步到 get_jobs（隐私红线）")
    out_file = os.path.join(paths.OUT_DIR, "getjobs-sync.json")
    if dry_run:
        _write_json(out_file, {"dry_run": True, "base_url": base, "ai": payload["ai"], "boss_config": payload["boss_config"],
                               "boss_blacklist": payload["boss_blacklist"], "liepin_config": liepin_cfg})
        note = "dry-run 仅生成待同步载荷 → {0}；未调用 get_jobs；载荷只包含 S1 字段（intro/greeting/期望薪资/黑名单/关键词/城市）".format(paths.rel(out_file))
        log_sync(conn, "gen_getjobs.py", "get_jobs", "dry-run", "", note)
        return {"target": "get_jobs", "ok": True, "dry_run": True, "out": out_file, "paylaed": payload["boss_config"],
                "liepin_config": liepin_cfg, "note": note}

    # 1) 读现有配置（失败即不写，保证不改源码/不改坏库）
    code, ai_resp, err = _curl_json("GET", base + "/api/ai/config")
    if code != 200 or not (type(ai_resp) is dict):
        note = "无法连接 get_jobs REST {0}（HTTP {1}）：请先启动 get_jobs（gradlew.bat bootRun）；本次未写入".format(base, code)
        log_sync(conn, "gen_getjobs.py", "get_jobs", "失败", "", note)
        raise errors.JobFinderError(note)
    code2, cfg_resp, err2 = _curl_json("GET", base + "/api/config")
    code3, boss_resp, err3 = _curl_json("GET", base + "/api/boss/config")
    code4, liepin_resp, err4 = _curl_json("GET", base + "/api/liepin/config")
    snap_file = os.path.join(paths.BACKUP_DIR, "getjobs-config-{0}.json".format(_backup_stamp()))
    _write_json(snap_file, {"captured_at": utils.now_iso(), "ai": ai_resp, "config": cfg_resp if code2 == 200 else None,
                            "boss": boss_resp if code3 == 200 else None,
                            "liepin": liepin_resp if code4 == 200 else None})
    existing_ai = (ai_resp.get("data") or {}) if type(ai_resp) is dict else {}
    prompt = existing_ai.get("prompt") or existing_ai.get("prompt_text") or ""
    if not prompt:
        prompt = "根据个人介绍与岗位 JD 生成一句诚实的打招呼语。只使用给定事实，不编造经历、学历或薪资期望。"
    # 2) AI 配置
    c1, r1, e1 = _curl_json("POST", base + "/api/ai/config", {"introduce": payload["ai"]["introduce"], "prompt": prompt})
    if c1 != 200 or not (type(r1) is dict and r1.get("success") is True):
        raise errors.JobFinderError("写 ai.config 失败：HTTP {0} {1}".format(c1, r1))
    # 3) boss_config 选择性字段：只 PUT 已知键；服务端是选择性更新首条
    c2, r2, e2 = _curl_json("PUT", base + "/api/boss/config", payload["boss_config"])
    if c2 != 200:
        raise errors.JobFinderError("写 boss_config 失败：HTTP {0} {1}".format(c2, r2))
    # 3b) 猎聘配置（keywords / city）选择性更新；未配置则跳过
    if liepin_cfg:
        c3, r3, e3 = _curl_json("PUT", base + "/api/liepin/config", liepin_cfg)
        if c3 != 200:
            raise errors.JobFinderError("写 liepin_config 失败：HTTP {0} {1}".format(c3, r3))
    # 4) blacklist 逐条添加
    for item in payload["boss_blacklist"]:
        _curl_json("POST", base + "/api/boss/config/blacklist", {"type": item["type"], "value": item["value"], "keyword": item["value"]})
    # 5) 回读校验
    ch, check_ai, _e = _curl_json("GET", base + "/api/ai/config")
    ok_ai = ch == 200 and type(check_ai) is dict and ((check_ai.get("data") or {}).get("introduce") == payload["ai"]["introduce"])
    cb, check_boss, _e = _curl_json("GET", base + "/api/boss/config")
    bc = (check_boss or {}).get("config", {}) if type(check_boss) is dict else {}
    ok_say = str(bc.get("sayHi", "")) == payload["boss_config"]["sayHi"]
    ok_liepin = True
    if liepin_cfg:
        cl, check_liepin, _e = _curl_json("GET", base + "/api/liepin/config")
        lc = (check_liepin or {}).get("config", {}) if type(check_liepin) is dict else {}
        ok_liepin = cl == 200 and all(str(lc.get(k, "")) == str(v) for k, v in liepin_cfg.items())
    status = "成功" if (ok_ai and ok_say and ok_liepin) else "失败"
    # 回读后的有效配置另存一份，便于 diff / 回滚
    after_file = os.path.join(paths.OUT_DIR, "getjobs-after.json")
    _write_json(after_file, {"checked_at": utils.now_iso(), "ai": check_ai, "boss_config": bc, "ok_ai": ok_ai,
                             "ok_sayHi": ok_say, "ok_liepin": ok_liepin})
    note = "回读校验 introduce={0} sayHi={1} liepin={2}；写前快照 {3}".format(ok_ai, ok_say, ok_liepin, paths.rel(snap_file))
    log_sync(conn, "gen_getjobs.py", "get_jobs", status, snap_file, note)
    if status != "成功":
        raise errors.JobFinderError("get_jobs 回读校验失败：" + note)
    return {"target": "get_jobs", "ok": True, "status": status, "backup_path": snap_file, "after": after_file, "note": note, "dry_run": False}


# ---------------- gen_resume ----------------

def build_resume_html(profile):
    name = (profile.get("basic") or {}).get("name", "") or "姓名未填"
    basic = profile.get("basic") or {}
    inten = profile.get("intention") or {}

    def esc(v):
        return str(v or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    parts = ["<!DOCTYPE html>", "<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
             "<title>{0} · 简历</title>".format(esc(name)),
             "<style>body{font-family:Arial,'Microsoft YaHei',sansif;max-width:820px;margin:32px auto;line-height:1.6;color:#1f2933}h1{margin:0 0 4px}h2{border-bottom:2px solid #245c8a;color:#245c8a;font-size:15px;margin-top:18px}p,li{font-size:13px}.meta{color:#555;font-size:13px}.tag{display:inline-block;background:#eaf2fa;border-radius:4px;padding:2px 8px;margin:2px}</style></head><body>"]
    parts.append("<h1>{0}</h1>".format(esc(name)))
    meta = " | ".join([x for x in [basic.get("phone"), basic.get("email"), basic.get("current_city"), inten.get("role"), inten.get("available_from") and ("可到岗 " + str(inten.get("available_from")))] if x])
    parts.append("<p class=\"meta\">{0}</p>".format(esc(meta)))
    if profile.get("intro"):
        parts.append("<h2>个人概述</h2><p>{0}</p>".format(esc(profile["intro"])))
    if profile.get("skills"):
        parts.append("<h2>专业技能</h2><p>" + "".join(["<span class=\"tag\">{0}</span>".format(esc((s or {}).get("name", ""))) for s in profile["skills"]]) + "</p>")
    if profile.get("experience"):
        parts.append("<h2>工作经历</h2>")
        for ex in profile["experience"]:
            ex = ex or {}
            parts.append("<p><strong>{0} · {1}</strong><br>{2} – {3}<br>{4}</p>".format(esc(ex.get("company")), esc(ex.get("title")), esc(ex.get("start")), esc(ex.get("end") or "至今"), esc(ex.get("summary"))))
    if profile.get("projects"):
        parts.append("<h2>项目经历</h2>")
        for pr in profile["projects"]:
            pr = pr or {}
            parts.append("<p><strong>{0} · {1}</strong><br>{2} – {3}<br>{4}</p>".format(esc(pr.get("name")), esc(pr.get("role")), esc(pr.get("start")), esc(pr.get("end")), esc(pr.get("summary"))))
    if profile.get("education"):
        parts.append("<h2>教育背景</h2>")
        for ed in profile["education"]:
            ed = ed or {}
            parts.append("<p><strong>{0}</strong> · {1} · {2}<br>{3} – {4}</p>".format(esc(ed.get("school")), esc(ed.get("degree")), esc(ed.get("major")), esc(ed.get("start")), esc(ed.get("end"))))
    if inten:
        parts.append("<h2>求职意向</h2><p>方向：{0}；期望薪资：{1}；期望城市：{2}</p>".format(esc(inten.get("role")), esc(inten.get("expected_salary")), esc("、".join([str(x) for x in (inten.get("locations") or [])]))))
    parts.append("</body></html>")
    return "\n".join(parts)


def gen_resume(conn, dry_run=False, version=None, direction=""):
    profile = scoring.load_profile()
    html = build_resume_html(profile)
    paths.ensure_dir(paths.OUT_DIR)
    out = os.path.join(paths.OUT_DIR, "resume_base.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    ver = version or ("base-" + scoring.profile_version())
    now = utils.now_iso()
    conn.execute("DELETE FROM resumes WHERE version = ?", (ver,))
    conn.execute("INSERT INTO resumes (version, file_path, direction, diff_vs_base, created_at) VALUES (?,?,?,?,?)",
                 (ver, out, direction or (profile.get("intention") or {}).get("role", ""), "基于 profile.json 生成；未改事实", now))
    conn.commit()
    note = "已生成可打印简历 HTML → {0}（浏览器打印为 PDF）；PDF/DOCX/JPG 的自动导出留待本机 Office/PDF 工具链".format(paths.rel(out))
    log_sync(conn, "gen_resume.py", "resume", "已生成", "", note)
    return {"target": "resume", "ok": True, "out": out, "version": ver, "note": note, "dry_run": dry_run}


def run_sync(conn, target="all", dry_run=False):
    results = []
    if target in ("form-pilot", "all"):
        results.append(gen_formpilot(conn, dry_run=dry_run))
    if target in ("resume", "all"):
        results.append(gen_resume(conn, dry_run=dry_run))
    if target in ("get_jobs", "all"):
        results.append(gen_getjobs(conn, dry_run=dry_run))
    return {"ok": True, "dry_run": dry_run, "results": results, "profile_version": scoring.profile_version()}


def build_payload_checked(prof, blacklist=None, platform_cfg=None):
    """Final guard before anything leaves local: only S1 facts; reject sensitive values in intro/greeting."""
    prof = prof or {}
    intro = str(prof.get("intro", "") or "").strip()
    greting = str(prof.get("greeting", "") or "").strip()
    if not intro:
        raise errors.RuleError("profile.intro must not be empty (get_jobs ai.introduce)")
    if not greting:
        raise errors.RuleError("profile.greeting must not be empty (boss_config.sayHi fallback)")
    for item in _sensitives(prof):
        if item and (item in intro or item in greting):
            raise errors.RuleError("敏感字段值出现在 intro/greeting 中，已阻止同步到 get_jobs（隐私红线 S2/S3 不进 get_jobs）")
    sal = normalize.parse_salary((prof.get("intention") or {}).get("expected_salary", ""))
    boss = {"sayHi": greting, "enabledAi": 0, "sendImgResume": 0, "allowRepeatChat": 0}
    if platform_cfg:
        kw = str(platform_cfg.get("keywords") or "").strip()
        if kw:
            boss["keywords"] = kw
        city = str(platform_cfg.get("city") or "").strip()
        if city:
            first_city = re.split(r"[,，;；|/\s]+", city)[0].strip()
            if first_city:
                boss["cityCode"] = first_city
        boss["sendImgResume"] = 1 if platform_cfg.get("send_img_resume") else 0
        boss["allowRepeatChat"] = 1 if platform_cfg.get("allow_repeat_chat") else 0
    if sal is not None:
        boss["expectedSalaryMin"] = int(round(sal[0] / 1000.0))
        boss["expectedSalaryMax"] = int(round(sal[1] / 1000.0))
    bl = []
    for row in blacklist or []:
        typ = str(row.get("type", "")).lower()
        val = str(row.get("value", "")).strip()
        if not val:
            continue
        if typ == "keyword":
            typ = "job"
        if typ not in ("company", "recruiter", "job"):
            continue
        bl.append({"type": typ, "value": val, "reason": str(row.get("reason", "") or "")})
    return {"ai": {"introduce": intro, "prompt": ""}, "boss_config": boss, "boss_blacklist": bl, "safe": {"introduce": intro, "greting": greting}}


build_getjobs_payload = build_payload_checked
