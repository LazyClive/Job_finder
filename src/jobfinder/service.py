"""服务层小函数：profile 摘要、黑名单、同步日志、演示数据。"""
import os

from . import applications, db, deadlines, errors, jobs, metrics, optimizations, paths, scoring, syncjobs, utils


def profile_summary():
    import json
    target = paths.PROFILE_PATH
    out = {"path": paths.rel(target), "exists": os.path.exists(target), "version": scoring.profile_version(),
           "template": paths.rel(paths.PROFILE_TEMPLATE), "example": paths.rel(paths.PROFILE_EXAMPLE)}
    if not os.path.exists(target):
        out.update({"valid": False, "error": "尚未初始化，请运行 python -m jobfinder init"})
        return out
    try:
        with open(target, "r", encoding="utf-8") as fh:
            prof = json.loads(fh.read())
        out["valid"] = True
    except Exception as err:
        out.update({"valid": False, "error": str(err)})
        return out
    basic = prof.get("basic") or {}
    inten = prof.get("intention") or {}
    out.update({
        "name": basic.get("name", ""),
        "has_contact": bool(basic.get("phone") or basic.get("email")),
        "intention": {"role": inten.get("role", ""), "expected_salary": inten.get("expected_salary", ""),
                      "available_from": inten.get("available_from", ""), "locations": inten.get("locations") or []},
        "counts": {"education": len(prof.get("education") or []), "experience": len(prof.get("experience") or []),
                    "projects": len(prof.get("projects") or []), "skills": len(prof.get("skills") or [])},
        "has_intro": bool(str(prof.get("intro", "")).strip()),
        "has_greeting": bool(str(prof.get("greeting", "")).strip()),
        "has_sensitive": bool((prof.get("family") or {}).get("emergency_contact") or (prof.get("idcard") or {}).get("number")),
        "sensitive_note": "S3 高敏字段只允许进 form-pilot，脚本不同步 get_jobs",
    })
    return out


def list_blacklist(conn):
    return db.dicts(conn.execute("SELECT type, value, reason, created_at FROM blacklist ORDER BY created_at DESC"))


def add_blacklist(conn, data, now=None):
    data = dict(data or {})
    typ = str(data.get("type") or "").lower().strip()
    value = str(data.get("value") or "").strip()
    if typ not in ("company", "keyword", "recruiter", "job"):
        raise errors.JobFinderError("黑名单 type 只能是 company / keyword / recruiter / job")
    if not value:
        raise errors.JobFinderError("黑名单 value 必填")
    conn.execute("DELETE FROM blacklist WHERE type = ? AND value = ?", (typ, value))
    conn.execute("INSERT INTO blacklist (type, value, reason, created_at) VALUES (?,?,?,?)",
                 (typ, value, str(data.get("reason") or ""), now or utils.now_iso()))
    conn.commit()
    return {"type": typ, "value": value, "reason": str(data.get("reason") or "")}


def remove_blacklist(conn, data):
    typ = str((data or {}).get("type") or "").lower()
    value = str((data or {}).get("value") or "")
    conn.execute("DELETE FROM blacklist WHERE type = ? AND value = ?", (typ, value))
    conn.commit()
    return {"removed": True, "type": typ, "value": value}


def list_sync(conn):
    return db.dicts(conn.execute("SELECT * FROM sync_log ORDER BY id DESC LIMIT 100"))


def seed_demo(conn):
    """载入虚构演示数据（仅当库为空时允许），用于体验界面；不是真实岗位。"""
    existing = conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"]
    if existing:
        raise errors.ConflictError("岗位池已有数据，拒绝载入演示数据以免污染真实台账")
    today = utils.now_iso()
    sample = [
        {"source_platform": "官网", "company": "蓝海信息技术有限公司", "title": "前端开发工程师", "city": "上海", "salary_range": "15-25K",
         "job_url": "https://careers.example.invalid/lanhai/job/1001",
         "jd_text": "岗位职责：负责企业管理系统前端开发、组件库建设与性能优化。任职要求：熟悉 React、TypeScript、自动化测试；本科及以上学历；有前端开发相关经验优先；尽快到岗。工作地点上海。"},
        {"source_platform": "猎聘", "company": "星桥网络科技有限公司", "title": "前端开发工程师", "city": "杭州", "salary_range": "13-22K·14薪",
         "job_url": "https://jobs.example.invalid/star/job/2002",
         "jd_text": "【岗位描述】前端开发，负责表格、表单类组件库；熟悉 React、TypeScript，了解自动化测试。要求本科，1年以下经验可投，可实习，尽快到岗。"},
        {"source_platform": "BOSS", "company": "景和银行", "title": "前端开发工程师", "city": "上海", "salary_range": "8-10K",
         "job_url": "https://boss.example.invalid/job/3003",
         "jd_text": "负责网页前端开发，熟悉 React，本科及以上学历。"},
        {"source_platform": "校招官网", "company": "云图智能科技", "title": "前端开发工程师", "city": "上海", "salary_range": "20-35K",
         "job_url": "https://campus.example.invalid/job/4004",
         "jd_text": "负责大规模前端开发，React/TypeScript 组件库；要求硕士及以上学历，3年经验。"},
        {"source_platform": "BOSS", "company": "远航 keeper 外包", "title": "前端开发工程师", "city": "上海", "salary_range": "15-25K",
         "job_url": "https://boss.example.invalid/job/5005",
         "jd_text": "前端开发，React，TypeScript；本科；尽快到岗。"},
        {"source_platform": "BOSS", "company": "蓝海信息技术有限公司（上海）", "title": "前端开发工程师", "city": "上海市", "salary_range": "15-25K",
         "job_url": "https://boss.example.invalid/job/1001",
         "jd_text": "官网同岗在平台的重复发布，JD 文字不同。"},
    ]
    add_blacklist(conn, {"type": "company", "value": "远航", "reason": "演示：外包/劳务中介不进目标"})
    results = []
    for job in sample:
        try:
            res = jobs.add_job(conn, job, now=today, auto_score=True)
            results.append({"id": res.get("id"), "duplicate": res.get("duplicate"), "score": res.get("match_score"), "status": res.get("job_status")})
        except Exception as err:
            results.append({"error": str(err)})
    # 一条演示截止日历
    deadlines.add_dedline(conn, {"company": "景和银行", "title": "前端开发开发工程师（校招）", "dedline_date": "2027-01-15", "status": "open", "link": "https://campus.example.invalid/bank", "source": "手动演示", "notes": "演示：每周一 review"}, now=today)
    optimizations.create_opt(conn, {"phenomenon": "演示：猎聘投递 40 个，回复 1 个", "hypothesis": "招呼语过长且未突出项目经历", "change_desc": "将 greting 缩短为两句，突出组件库项目", "change_target": "profile.json.greeting", "effective_date": today[:10], "result": "", "conclusion": "继续观察"})
    optimizations.create_opt(conn, {"phenomenon": "演示：BOSS 投递 10 个，回复 0 个", "hypothesis": "岗位薪资低于期望", "change_desc": "M2 薪资维度硬过滤下限不变", "change_target": "M2 权重", "effective_date": today[:10], "result": "已回滚原筛选条件", "conclusion": "回滚"})
    return {"ok": True, "inserted": len([r for r in results if r.get("id")]), "results": results}


def reset_demo(conn):
    return {"ok": True}
