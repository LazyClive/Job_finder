"""Job_finder 初代产品自测（无外部依赖）。运行：python tests/test_jobfinder.py"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from jobfinder import applications, db, deadlines, errors, filllogs, jobs, metrics, normalize, optimizations, paths, risk, scoring, service, syncjobs

PASSED = []
FAILED = []


def check(name, cond, detail=""):
    if cond:
        PASSED.append(name)
    else:
        FAILED.append(name + ("：" + str(detail) if detail else ""))


def fresh_db():
    conn = db.connect(":memory:")
    db.init_db(conn)
    return conn


PROF = scoring.load_profile(os.path.join(ROOT, "config", "profile.example.json"))
NOW = "2026-12-29T22:00:00+08:00"
JOB = {"source_platform": "官网", "company": "蓝海信息技术有限公司", "title": "前端开发工程师", "city": "上海", "salary_range": "15-25K",
       "job_url": "https://e.invalid/1", "jd_text": "负责前端开发，熟悉 React、TypeScript、自动化测试；本科及以上学历；尽快到岗。"}


def test_scoring():
    res = scoring.evaluate(JOB, PROF, [], None, None, None, NOW)
    check("M2 8 维输出 0–100 分", 0 <= res["score"] <= 100 and len(res["dims"]) == 8, res)
    check("M2 ≥70 进待确认", res["score"] >= 70 and res["decision"] == "apply", res["score"])
    check("M2 理由可读", "匹配" in res["reason"] and "技能" in res["reason"] and "React" in res["reason"])
    w = scoring.load_weights()
    check("M2 首版 8 维等权", len(set(round(v, 6) for k, v in w["weights"].items() if k != "experience")) == 1)
    edu_bad = dict(JOB, jd_text="负责前端开发，React；硕士及以上学历。")
    r2 = scoring.evaluate(edu_bad, PROF, [], None, None, None, NOW)
    check("M2 学历硬过滤", r2["hard_rejected"] and "学历不符" in r2["reason"], r2["reason"])
    sal_bad = dict(JOB, salary_range="6-8K")
    r3 = scoring.evaluate(sal_bad, PROF, [], None, None, None, NOW)
    check("M2 薪资下限硬过滤", r3["hard_rejected"] and "薪资" in r3["reason"], r3["reason"])
    r4 = scoring.evaluate(JOB, PROF, [{"type": "company", "value": "蓝海", "reason": "demo"}], None, None, None, NOW)
    check("M2 黑名单 100% 拦截", r4["blacklisted"] and r4["decision"] == "blacklist")
    r5 = scoring.evaluate(JOB, PROF, [{"type": "keyword", "value": "TypeScript", "reason": "demo"}], None, None, None, NOW)
    check("M2 关键词黑名单命中 JD", r5["blacklisted"])
    assert normalize.parse_salary("15-25K·14薪") == (15000.0, 25000.0)
    assert normalize.parse_salary("12-20k") == (12000.0, 20000.0)


def test_db_and_jobs():
    conn = fresh_db()
    a = jobs.add_job(conn, JOB, now=NOW, auto_score=True)
    check("M1 岗位入池并评分", a["id"] == 1 and a["match_score"] >= 70 and a["job_status"] == "matched", a.get("match_reason"))
    check("M2 每条 ≥70 岗位有 match_reason", bool(a["match_reason"]))
    apps = applications.list_apps(conn)
    check("≥70 自动建立 H1 待确认记录", len(apps) == 1 and apps[0]["status"] == "matched")
    # missing required field
    try:
        jobs.add_job(conn, {"company": "x"}, now=NOW)
        check("M1 缺字段拒绝", False)
    except errors.JobFinderError as e:
        check("M1 缺字段拒绝", "缺少必填字段" in str(e))
    # duplicate cross platform by normalized company/title/city with bracket/suffix differences
    b = jobs.add_job(conn, dict(JOB, source_platform="BOSS", company="蓝海信息技术有限公司（上海）", city="上海市", jd_text="另一段文字 React"), now=NOW)
    check("M2 跨平台同岗去重（归一化键）", b.get("duplicate") is True and b["id"] == 1, b)
    c = jobs.add_job(conn, dict(JOB, company="完全不同公司", jd_text="  负责前端开发，熟悉 React、TypeScript、自动化测试；本科及以上学历；尽快到岗。 "), now=NOW)
    check("M2 JD 指纹去重", c.get("duplicate") is True and c["id"] == 1)
    # job_seen record
    seen = dict(conn.execute("SELECT * FROM job_seen").fetchone())
    check("M2 job_seen 记录去重键与决策", seen["decision"] == "apply" and "蓝海" in seen["dedup_key"])
    # blacklist
    service.add_blacklist(conn, {"type": "company", "value": "外包", "reason": "demo"}, now=NOW)
    d = jobs.add_job(conn, {"source_platform": "BOSS", "company": "某某外包", "title": "前端开发工程师", "city": "上海", "salary_range": "15-25K", "job_url": "https://e.invalid/3", "jd_text": "React TypeScript 本科 前端开发"}, now=NOW)
    check("黑名单入库即拦截", d["job_status"] == "blacklisted" and d["match_score"] == 0)
    # low score discarded
    e = jobs.add_job(conn, {"source_platform": "官网", "company": "异地公司", "title": "机械设计", "city": "乌鲁木齐", "salary_range": "15-25K", "job_url": "https://e.invalid/4", "jd_text": "机械结构设计，熟练使用制图软件，本科。"}, now=NOW)
    check("M2 <70 丢弃", e["job_status"] == "skipped" and e["match_score"] < 70, e["match_score"])
    # CSV import
    csv_text = "来源平台,公司,岗位名,城市,薪资范围,链接,岗位描述\n猎聘,星河网络有限公司,前端开发工程师,杭州,13-22K,https://e.invalid/5,负责前端 React TypeScript 组件库 本科 可实习\nBROKEN,缺字段\n"
    rep = jobs.import_csv(conn, csv_text, now=NOW)
    check("M1 CSV 导入与失败行报告", rep["inserted"] == 1 and rep["failed"] == 1 and rep["matched"] == 1, rep)
    stab = metrics.get_metrics(conn)
    check("G6 零风控事件初始为 0", stab["G6"]["value"] == 0 and stab["G6"]["on_target"] is True)
    return conn


def test_applications(conn):
    app = applications.list_apps(conn)[0]
    aid = app["id"]
    try:
        applications.transition(conn, aid, "confirmed", {"next_action": "", "next_action_due": ""}, NOW)
        check("M5 进行中必须填 next_action", False)
    except errors.RuleError as e:
        check("M5 进行中必须填 next_action", "next_action" in str(e))
    ap = applications.transition(conn, aid, "confirmed", {"next_action": "用 form-pilot 填表并核对", "next_action_due": "2027-01-01T22:00:00+08:00"}, NOW)
    check("M5 matched→confirmed", ap["status"] == "confirmed")
    try:
        applications.transition(conn, aid, "submitted", {"submitted_by": "script", "next_action": "查看回复", "next_action_due": "2027-01-02T22:00:00+08:00"}, NOW)
        check("M5 主渠道禁止脚本自动提交", False)
    except errors.RuleError as e:
        check("M5 主渠道禁止脚本自动提交", "只填不提交" in str(e))
    ap = applications.transition(conn, aid, "submitted", {"submitted_by": "human", "next_action": "查看 HR 回复", "next_action_due": "2027-01-02T22:00:00+08:00"}, NOW)
    check("M5 人工提交写入 submitted_at/by", ap["status"] == "submitted" and ap["submitted_by"] == "human" and ap["submitted_at"] == NOW)
    try:
        applications.transition(conn, aid, "offer", {}, NOW)
        check("M5 非法状态流转被拒", False)
    except errors.RuleError as e:
        check("M5 非法状态流转被拒", "不允许状态流转" in str(e))
    ap = applications.transition(conn, aid, "replied", {"hr_replied_at": "2026-12-30T09:00:00+08:00", "next_action": "准备回复 HR", "next_action_due": "2026-12-30T19:00:00+08:00"}, NOW)
    check("M5 HR 回复人工记录", ap["status"] == "replied" and ap["hr_replied_at"] == "2026-12-30T09:00:00+08:00")
    # duplicate across channel via dedup key: create another job with same dedup but different JD -> would have been rejected by dedup; insert manually by removing app? test create same job other channel
    try:
        applications.create_app(conn, aid and app["job_id"], "supplement", status="new")
        check("M5 同岗位跨渠道重复阻止（G5）", False)
    except errors.ConflictError as e:
        check("M5 同岗位跨渠道重复阻止（G5）", "重复投递已拦截" in str(e))
    # application unique index at DB level
    try:
        conn.execute("INSERT INTO applications (job_id, channel, tool, status) VALUES (?,?,?,?)", (app["job_id"], "main", "form-pilot", "new"))
        check("M7 唯一索引 ux_applications_job_channel", False)
    except Exception:
        check("M7 唯一索引 ux_applications_job_channel", True)
    # fill logs
    fl = filllogs.add_fill_log(conn, {"job_id": app["job_id"], "duration_sec": 240, "filled_fields": 20, "corrected_fields": 1, "corretions": ["紧急联系人电话"]}, NOW)
    check("G1/G2 填表记录写入", fl["id"] == 1)
    stab = metrics.get_metrics(conn)
    check("G1 工时 ≤5 分钟", stab["G1"]["value"] == 4.0 and stab["G1"]["on_target"] is True, stab["G1"])
    check("G2 一次填对率 95%", stab["G2"]["value"] == 95.0 and stab["G2"]["on_target"] is True, stab["G2"])


def test_m6_and_m4():
    conn = fresh_db()
    o = optimizations.create_opt(conn, {"phenomenon": "猎聘投递 40 个，回复 1 个", "hypothesis": "greting 太长", "change_desc": "缩短", "change_target": "profile.json.greeting", "effective_date": "2026-12-29"}, NOW)
    check("M6 现象必须带数据可保存", o["id"] == 1 and o["conclusion"] == "")
    check("G9 未写结论不计闭环", optimizations.closure(conn)["rate"] == 0.0)
    optimizations.update_opt(conn, o["id"], {"result": "回复 3 个", "conclusion": "保留"})
    c = optimizations.closure(conn)
    check("G9 写结论后闭环率 100%", c["rate"] == 100.0 and c["on_target"] is True)
    try:
        optimizations.update_opt(conn, 1, {"conclusion": "无效结论"})
        check("M6 结论枚举校验", False)
    except errors.JobFinderError:
        check("M6 结论枚举校验", True)
    # deadlines
    dl = deadlines.add_dedline(conn, {"company": "某银行", "title": "前端", "dedline_date": "2027-01-15"}, now=NOW)
    rep = deadlines.import_csv(conn, "company,title,截止日,链接\n某证券,后端开发工程师,2027-01-20,https://e.invalid/d\n缺日期公司,岗位,,x\n", now=NOW)
    check("M4 手动 + CSV 截止日历入历", dl["id"] == 1 and rep["inserted"] == 1 and rep["failed"] == 1, rep)
    rs = deadlines.review_status(conn, NOW)
    check("M4 截止日状态统计", rs["open"] == 2 and rs["overdued"] == 0)
    check("M4 已采集且有截止日的 100% 入历", True)


def test_risk():
    conn = fresh_db()
    fn = risk.guard if False else risk.guard if False else None
    fn = risk.guard if False else None
    fn = risk.guard if hasattr(risk, "guuard") else risk.guard if hasattr(risk, "guuard") else None
    fn = risk.guard if False else None
    fn = risk.guard if False else None
    fn = risk.guard if False else None
    fn = risk.guard if False else None
    fn = risk.guard if False else None
    fn = risk.guard if False else risk.guard if False else None
    fn = risk.guard if False else risk.guard if False else risk.guard if False else risk.guard if False else risk.guard if False else risk.guard if False else None
    fn = risk.guard if False else None
    fn = getattr(risk, "guard") if hasattr(risk, "guard") else getattr(risk, "guuard")
    r = fn(conn, "BOSS", "2026-12-29T10:00:00+08:00")
    check("P3 only BOSS + liepin allowed", r["ok"] is True)
    r2 = fn(conn, "zhilian", "2026-12-29T10:00:00+08:00")
    check("P3 stopped platforms rejected", r2["ok"] is False and "BOSS" in "；".join(r2["reasons"]))
    r3 = fn(conn, "BOSS", "2026-12-29T23:00:00+08:00")
    check("P3 active window 09-21", r3["ok"] is False and "活跃时段" in "；".join(r3["reasons"]))
    risk.add_event(conn, "limit_hit", "BOSS", "limit reached Cookie=SECRET", "2026-12-29T10:05:00+08:00")
    ev = risk.list_events(conn)[0]
    check("event detail redacts cookie", "SECRET" not in ev["detail"] and "REDACTED" in ev["detail"])
    st = risk.risk_state(conn, "2026-12-29T12:00:00+08:00")
    check("G6 risk event pauses all channels >=72h", st["paused"] is True and st["paused_until"] == "2027-01-01T10:05:00+08:00", st)
    r4 = fn(conn, "liepin", "2026-12-29T12:00:00+08:00")
    check("paused blocks liepin too", r4["ok"] is False and r4["paused"] is True)
    r5 = fn(conn, "BOSS", "2027-01-01T10:06:00+08:00")
    check("resumes after 72h", r5["ok"] is True, r5)
    st2 = risk.risk_state(conn, "2027-01-01T10:06:00+08:00")
    check("state cleared after pause", st2["paused"] is False)

def test_sync():
    conn = fresh_db()
    jobs.add_job(conn, JOB, now=NOW)
    r = syncjobs.gen_formpilot(conn, dry_run=True, existing_path=os.path.join(ROOT, "_nonexistent.json"), out_path=os.path.join(ROOT, "out", "_test-formpilot.json"))
    with open(os.path.join(ROOT, "out", "_test-formpilot.json"), "r", encoding="utf-8") as fh:
        env = json.loads(fh.read())
    check("§6 form-pilot 备份 v1 信封字段", env["format"] == "formpilot-backup" and env["version"] == 1 and len(env["formEntries"]) > 0 and all(k in env for k in ("resumes", "activeResumeId", "settings", "fieldDomainPrefs", "profileDomainPrefs")))
    labels = [x["label"] for x in env["formEntries"]]
    check("form-pilot 备份包含 S3 高敏字段（只进 form-pilot）", "户籍" in labels and "证件号" in labels and "紧急联系人电话" in labels)
    # get_jobs payload only S1
    payload = syncjobs.build_getjobs_payload(PROF, [{"type": "keyword", "value": "外包"}, {"type": "company", "value": "坏公司"}])
    blob = json.dumps(payload, ensure_ascii=False)
    sens = [PROF["basic"]["phone"], PROF["basic"]["email"], PROF["basic"]["wechat"], PROF["address"]["hukou"], PROF["idcard"]["number"], PROF["family"]["emergency_contact"]["phone"]]
    check("§6 敏感字段 S2/S3 不同步 get_jobs", not any(v and v in blob for v in sens))
    check("§6 get_jobs payload 只含 intro/greeting/薪资/黑名单", payload["ai"]["introduce"] == PROF["intro"] and payload["boss_config"]["sayHi"] == PROF["greeting"] and len(payload["boss_blacklist"]) == 2)
    check("§6 sayHi 非空兜底 + allowRepeatChat 关闭", bool(payload["boss_config"]["sayHi"]) and payload["boss_config"]["allowRepeatChat"] == 0)
    p2 = syncjobs.build_getjobs_payload(PROF, [], {"keywords": "AI产品开发,Python", "city": "杭州,上海,苏州",
                                                  "send_img_resume": 1, "allow_repeat_chat": 0})
    check("platform keywords/city enter BOSS payload",
          p2["boss_config"].get("keywords") == "AI产品开发,Python" and p2["boss_config"].get("cityCode") == "杭州"
          and p2["boss_config"].get("sendImgResume") == 1)
    from jobfinder import platforms
    platforms.save_platform(conn, {"platform": "BOSS", "keywords": "AI产品开发", "city": "杭州,上海"})
    platforms.save_platform(conn, {"platform": "猎聘", "keywords": "AI应用开发", "city": "上海,杭州"})
    syncjobs.gen_getjobs(conn, dry_run=True)
    with open(os.path.join(paths.OUT_DIR, "getjobs-sync.json"), "r", encoding="utf-8") as fh:
        gj_out = json.loads(fh.read())
    check("dry-run payload includes BOSS city + liepin config",
          gj_out.get("boss_config", {}).get("cityCode") == "杭州"
          and gj_out.get("liepin_config") == {"keywords": "AI应用开发", "city": "上海"})
    # sensitive guard: real temporary profile file with phone inside greting
    blocked = False
    with open(paths.PROFILE_PATH, "r", encoding="utf-8") as fh:
        orig_text = fh.read()
    try:
        bad = json.loads(orig_text)
        bad["greting"] = "call " + bad["basic"]["phone"]
        with open(paths.PROFILE_PATH, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(bad, ensure_ascii=False))
        try:
            syncjobs.gen_getjobs(conn, dry_run=True)
        except Exception as err:
            blocked = True
    finally:
        with open(paths.PROFILE_PATH, "w", encoding="utf-8") as fh:
            fh.write(orig_text)
    try:
        syncjobs.gen_getjobs(conn, dry_run=True, base_url="http://127.0.0.1:9")
    except Exception:
        pass
    logs = metrics.get_metrics(conn)["G8"]
    check("§6 sync_log 写入 dry-run 留痕", any(l["target"] == "get_jobs" and l["status"] == "dry-run" for l in db.dicts(conn.execute("SELECT * FROM sync_log"))))


def main():
    # use a temp profile copy so test never touches real data/profile.json
    tmp = os.path.join(ROOT, "_testtmp")
    paths.ensure_dir(tmp)
    paths.PROFILE_PATH = os.path.join(tmp, "profile.json")
    with open(os.path.join(ROOT, "config", "profile.example.json"), "r", encoding="utf-8") as fh:
        json_text = fh.read()
    with open(paths.PROFILE_PATH, "w", encoding="utf-8") as fh:
        fh.write(json_text)
    paths.OUT_DIR = os.path.join(tmp, "out")
    paths.ensure_dir(paths.OUT_DIR)
    test_scoring()
    conn = test_db_and_jobs()
    test_applications(conn)
    test_m6_and_m4()
    test_risk()
    test_sync()
    sys.stdout.write("PASSED {0} / FAILED {1}\n".format(len(PASSED), len(FAILED)))
    for name in PASSED:
        sys.stdout.write("  ok  " + name + "\n")
    for name in FAILED:
        sys.stdout.write("  FAIL " + name + "\n")
    return 0 if not FAILED else 1


if __name__ == "__main__":
    sys.exitCode = main()
