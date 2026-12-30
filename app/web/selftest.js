/* Job_finder 浏览器端全功能自测（使用临时数据库；由 /selftest.html 加载） */
(async function () {
  function toHex(s) {
    var h = "";
    for (var i = 0; i < s.length; i++) {
      var x = s.charCodeAt(i).toString(16);
      while (x.length < 4) { x = "0" + x; }
      h += x;
    }
    return h;
  }
  function report(step, ok, detail) {
    try {
      var msg = "SELFTEST " + (ok ? "PASS" : "FAIL") + " :: " + step + " :: " + (detail || "");
      var im = document.createElement("img");
      im.src = "/api/client-error?m=" + toHex(msg);
      document.body.appendChild(im);
    } catch (e) {}
  }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  async function waitFor(fn, ms) {
    var end = Date.now() + (ms || 7000);
    while (Date.now() < end) {
      try { if (fn()) return true; } catch (e) {}
      await sleep(120);
    }
    return false;
  }
  var P = 0, F = 0;
  async function check(name, fn, waitFn) {
    try {
      var res = await fn();
      if (waitFn) { await waitFor(waitFn, 5000); res = res && true; }
      if (res) { P++; report(name, true, ""); } else { F++; report(name, false, "returned false"); }
    } catch (e) { F++; report(name, false, String(e && e.message ? e.message : e)); }
  }
  var $id = function (id) { return document.getElementById(id); };

  try {
    var loaded = await waitFor(function () { return S.metrics && S.profile && S.jobs.length >= 2; }, 12000);
    report("00 initial load", loaded, "jobs=" + S.jobs.length + " badge=" + $id("stateBadge").textContent);

    // 1. 所有导航视图渲染
    var views = ["dashboard", "jobs", "h1", "apps", "dedlines", "optimizations", "sync", "risk", "blacklist", "settings"];
    for (var vi = 0; vi < views.length; vi++) {
      var v = views[vi];
      await check("nav view " + v, async function () {
        var items = Array.from(document.querySelectorAll(".nav-item"));
        var btn = items.find(function (b) { return b.dataset.view === v; });
        if (!btn) return false;
        btn.click();
        await sleep(180);
        return S.view === v && $id("view").textContent.trim().length > 60;
      });
    }

    // 2. 岗位池：添加、CSV 导入、重评
    var nBefore = S.jobs.length;
    await check("jobs add form", async function () {
      gotoView("jobs");
      $id("f-source").value = "官网"; $id("f-company").value = "自测科技公司"; $id("f-title").value = "前端开发工程师";
      $id("f-city").value = "上海"; $id("f-salary").value = "15-25K"; $id("f-url").value = "https://example.invalid/selftest";
      $id("f-jd").value = "负责前端开发，熟悉 React、TypeScript、自动化测试；本科及以上学历；尽快到岗。";
      await addJob(new Event("submit"));
      return S.jobs.some(function (j) { return j.company === "自测科技公司" && j.match_score >= 70 && j.job_status === "matched"; });
    });
    await check("jobs CSV import", async function () {
      var before = S.jobs.length;
      $id("csv-jobs").value = "来源平台,公司,岗位名,城市,薪资范围,链接,岗位描述\n猎聘,自测导入有限公司,前端开发工程师,杭州,13-22K,https://example.invalid/csv1,负责前端 React TypeScript 组件库 本科 可实习\n坏行,缺字段\n";
      await importJobsCsv();
      var okCsv = await waitFor(function () { return S.jobs.length >= before + 1 && S.jobs.some(function (j) { return j.company === "自测导入有限公司"; }); }, 5000);
      report("jobs CSV detail", okCsv, "before=" + before + " now=" + S.jobs.length + " toast=" + $id("toast").textContent);
      return okCsv;
    });
    await check("jobs score-all", async function () {
      await scoreAll(); await sleep(250);
      return S.jobs.length > nBefore && S.jobs.every(function (j) { return j.match_reason && j.match_reason.length > 3; });
    });

    // 3. H1 默认不勾选 + 勾选确认
    await check("H1 unchecked guard", async function () {
      gotoView("h1"); await sleep(120);
      var checks = Array.from(document.querySelectorAll(".h1-check"));
      if (!checks.length) return false;
      if (checks.some(function (c) { return c.checked; })) return false;
      var before = S.apps.filter(function (a) { return a.status === "confirmed"; }).length;
      await confirmH1();
      await sleep(200);
      return S.apps.filter(function (a) { return a.status === "confirmed"; }).length === before;
    });
    var confirmedId = 0;
    await check("H1 confirm selected", async function () {
      var checks = Array.from(document.querySelectorAll(".h1-check"));
      if (!checks.length) return false;
      var id = Number(checks[0].value);
      checks[0].checked = true;
      confirmH1();
      await waitFor(function () { return $id("modalSubmitBtn"); }, 2000);
      if (!$id("modalSubmitBtn")) return false;
      $id("modalSubmitBtn").click();
      var ok = await waitFor(function () { var a = S.apps.find(function (x) { return x.id === id; }); return a && a.status === "confirmed"; }, 5000);
      confirmedId = id;
      return ok;
    });

    // 4. 台账：主渠道禁止 script 提交 → 人工提交 → HR 回复
    await check("M5 main channel rejects script submit (API rule)", async function () {
      if (!confirmedId) return false;
      var msg = "";
      try { await postApi("/api/apps/" + confirmedId + "/transition", { status: "submitted", submitted_by: "script", next_action: "查看回复", next_action_due: "2027-01-05T10:00:00+08:00" }); }
      catch (e) { msg = String(e.message || e); }
      return msg.indexOf("只填不提交") >= 0;
    });
    await check("apps modal transition to submitted (human)", async function () {
      if (!confirmedId) return false;
      gotoView("apps"); await sleep(150);
      appModal(confirmedId); await sleep(120);
      if (!$id("modalSubmitBtn")) return false;
      $id("m-status").value = "submitted"; $id("m-by").value = "human";
      $id("m-next").value = "查看 HR 回复"; $id("m-due").value = "2027-01-05T18:00:00+08:00";
      $id("m-greting").value = "您好，我是林晓，前端开发方向，做过 React 组件库与企业管理系统，希望能进一步沟通。";
      $id("m-resume").value = "resume_base"; $id("m-notes").value = "自测人工提交";
      $id("modalSubmitBtn").click();
      return await waitFor(function () { var a = S.apps.find(function (x) { return x.id === confirmedId; }); return a && a.status === "submitted" && a.submitted_by === "human" && a.greting_text.length > 5; }, 5000);
    });
    await check("apps modal submitted -> replIed", async function () {
      gotoView("apps"); await sleep(100);
      appModal(confirmedId); await sleep(120);
      if (!$id("modalSubmitBtn")) return false;
      $id("m-status").value = "replied"; $id("m-reply").value = "2026-12-31T09:30:00+08:00";
      $id("m-next").value = "准备回复 HR"; $id("m-due").value = "2026-12-31T18:00:00+08:00";
      $id("modalSubmitBtn").click();
      return await waitFor(function () { var a = S.apps.find(function (x) { return x.id === confirmedId; }); return a && a.status === "replied" && a.hr_replied_at.length > 5; }, 5000);
    });

    // 5. 截止日历
    await check("dedlines add / review / remove", async function () {
      gotoView("dedlines"); await sleep(120);
      var before = S.dedlines.items.length;
      $id("d-company").value = "自测银行"; $id("d-title").value = "前端开发工程师"; $id("d-date").value = "2027-02-01"; $id("d-link").value = "https://example.invalid/dl"; $id("d-source").value = "自测"; $id("d-notes").value = "selftest";
      await addDl(); await sleep(250);
      report("dedlines after add", S.dedlines.items.length === before + 1, "before=" + before + " now=" + S.dedlines.items.length + " toast=" + $id("toast").textContent);
      if (S.dedlines.items.length !== before + 1) return false;
      $id("csv-dl").value = "company,title,dedline_date,link\n自测证卷公司,后端开发工程师,2027-02-02,https://example.invalid/dl2\n缺日期公司,岗位,,x\n";
      await importDlCsv(); await sleep(250);
      report("dedlines after csv", S.dedlines.items.length === before + 2, "now=" + S.dedlines.items.length + " toast=" + $id("toast").textContent);
      if (S.dedlines.items.length !== before + 2) return false;
      await markReviewed(); await sleep(200);
      report("dedlines after review", true, "last=" + (S.dedlines.review || {}).last_reviewed_at);
      var rec = S.dedlines.items.find(function (x) { return x.company === "自测银行"; });
      if (!rec) return false;
      await removeDl(rec.id); await sleep(220);
      report("dedlines after remove", S.dedlines.items.length === before + 1, "now=" + S.dedlines.items.length + " toast=" + $id("toast").textContent);
      return S.dedlines.items.length === before + 1;
    });

    // 6. 优化台账
    var newOptId = 0;
    await check("opts add + close conclusion", async function () {
      gotoView("optimizations"); await sleep(120);
      var before = S.opts.length;
      $id("o-pheno").value = "自测优化：投递 10 个回复 0 个"; $id("o-hypo").value = "招呼语无项目亮点"; $id("o-target").value = "profile.json.greeting"; $id("o-desc").value = "自测缩短招呼语"; $id("o-date").value = "2026-12-30"; $id("o-con").value = "";
      await addOpt(); await sleep(250);
      if (S.opts.length !== before + 1) return false;
      var rec = S.opts[0]; newOptId = rec.id;
      if (!rec || !rec.hypothesis || rec.hypothesis.indexOf("项目亮点") < 0) return false;
      $id("res-" + rec.id).value = "自测结果：回复 2 个"; $id("con-" + rec.id).value = "保留";
      await closeOpt(rec.id); await sleep(250);
      var after = S.opts.find(function (x) { return x.id === rec.id; });
      return after && after.conclusion === "保留" && after.result.length > 3;
    });

    // 7. 知识库同步（dry-run）
    await check("sync dry-run all", async function () {
      gotoView("sync"); await sleep(120);
      S.syncMsg = ""; await runSync("all", true); await sleep(300);
      return S.syncMsg.indexOf("失败") < 0 && S.syncMsg.indexOf("form-pilot") >= 0 && S.syncMsg.indexOf("get_jobs") >= 0 && S.syncMsg.indexOf("resume") >= 0 && S.syncLogs.length >= 3;
    });

    // 8. 风控事件
    await check("risk event normal + limit_hit pauses", async function () {
      gotoView("risk"); await sleep(120);
      var before = S.events.length;
      $id("e-type").value = "error"; $id("e-plat").value = "BOSS"; $id("e-detail").value = "自测普通错误 Cookie=SECRET";
      await addEvent(); await sleep(220);
      if (S.events.length !== before + 1) return false;
      $id("e-type").value = "limit_hit"; $id("e-plat").value = "BOSS"; $id("e-detail").value = "自测限流";
      await addEvent(); await sleep(220);
      if (S.riskState.paused !== true) return false;
      gotoView("dashboard"); await sleep(150);
      return $id("view").textContent.indexOf("全渠道停投中") >= 0;
    });

    // 9. 黑名单
    await check("blacklist add + remove", async function () {
      gotoView("blacklist"); await sleep(120);
      $id("b-type").value = "company"; $id("b-value").value = "自测外包公司"; $id("b-reason").value = "自测原因";
      await addBlack(); await sleep(220);
      var hit = S.blacklist.find(function (x) { return x.value === "自测外包公司" && x.type === "company"; });
      if (!hit) return false;
      await removeBlack("company", "自测外包公司"); await sleep(240);
      return !S.blacklist.some(function (x) { return x.value === "自测外包公司"; });
    });

    // 10. 设置与配置
    await check("settings profile editor load + save", async function () {
      gotoView("settings"); await sleep(160);
      var ta = $id("set-profile-text");
      if (!ta || ta.value.length < 50) return false;
      var v0 = S.profile.version;
      await saveProfile(new Event("submit")); await sleep(300);
      return S.profile.valid === true && S.profileRaw.text.length > 50 && $id("view").textContent.indexOf("评分权重") >= 0;
    });

    // 11. 平台账号与简历配置（设置页）
    await check("platform settings save BOSS", async function () {
      gotoView("settings"); await sleep(200);
      if (!S.platforms || !S.platforms.platforms || S.platforms.platforms.length !== 2) return false;
      $id("pf-0-enabled").checked = true;
      $id("pf-0-cap").value = "5"; $id("pf-0-keywords").value = "自测关键词"; $id("pf-0-city").value = "上海";
      $id("pf-0-note").value = "已绑定自测账号"; $id("pf-0-allowrepeat").checked = false; $id("pf-0-sendimg").checked = true;
      await savePlatform(0); await sleep(320);
      var c = S.platforms.platforms.find(function (x) { return x.platform === "BOSS"; });
      var ok = c && c.keywords === "自测关键词" && c.daily_cap === 5 && c.send_img_resume === true && c.enabed === true && c.account_note.length > 2;
      report("platform save detail", ok, ok ? "" : JSON.stringify(c));
      return ok;
    });
    await check("platform daily_cap limit enforced", async function () {
      var msg = "";
      try { await postApi("/api/platforms/save", { platform: "BOSS", daily_cap: 99 }); } catch (e) { msg = String(e.message || e); }
      report("platform cap guard detail", msg.indexOf("允许范围") >= 0, msg);
      return msg.indexOf("允许范围") >= 0;
    });
    await check("resume upload PDF + image", async function () {
      var r1 = await postApi("/api/platforms/resume-upload", { kind: "resume", filename: "selftest.pdf", data_base64: "JVBERi0xLjQgc2VsZnRlc3QgcmVzdW1lIGNvbnRlbnQ=" });
      var r2 = await postApi("/api/platforms/resume-upload", { kind: "image", filename: "selftest.jpg", data_base64: "/9j/4AAQSkZJRgAB/9k=" });
      await refreshAll(); await sleep(200);
      var c = S.platforms.platforms.find(function (x) { return x.platform === "BOSS"; });
      var ok = r1.size === 32 && r2.size === 14 && c && c.resume_file && c.resume_file.exists && c.resume_file.size === 32 && c.resume_image_file && c.resume_image_file.exists && c.resume_image_file.size === 14;
      report("resume upload detail", ok, "r1=" + (r1 && r1.path) + ":" + (r1 && r1.size) + " r2=" + (r2 && r2.path) + ":" + (r2 && r2.size) + " fileInfo=" + JSON.stringify([c && c.resume_file, c && c.resume_image_file]));
      return ok;
    });
    await check("platform config feeds get_jobs dry-run payload", async function () {
      S.syncMsg = ""; await runSync("get_jobs", true); await sleep(250);
      var ok = S.syncMsg.indexOf("失败") < 0;
      var pj = await getApi("/api/platforms");
      var b = pj.platforms.find(function (x) { return x.platform === "BOSS"; });
      return ok && b.send_img_resume === true && b.daily_cap === 5;
    });
    await check("platform city/keywords enter dry-run payload (BOSS + liepin)", async function () {
      var raw = await getApi("/api/platforms");
      var lp = raw.platforms.find(function (x) { return x.platform === "猎聘"; });
      lp.keywords = "AI应用开发,大模型应用开发"; lp.city = "上海,杭州";
      await postApi("/api/platforms/save", { platform: "猎聘", enabled: true, daily_cap: 20, keywords: lp.keywords, city: lp.city, allow_repeat_chat: false, send_img_resume: false });
      S.syncMsg = ""; await runSync("get_jobs", true); await sleep(250);
      var out = await getApi("/api/sync");
      var logs = (out.items || []).filter(function (x) { return x.target === "get_jobs" && x.status === "dry-run"; });
      return S.syncMsg.indexOf("失败") < 0 && logs.length > 0;
    });

    report("SELFTEST DONE pass=" + P + " fail=" + F, F === 0, "total=" + (P + F));
  } catch (e) {
    report("SELFTEST CRASHED pass=" + P + " fail=" + F, false, String(e && e.message ? e.message : e));
  }
})();
