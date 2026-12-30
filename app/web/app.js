/* Job_finder 初代产品前端：单文件、原生 JS、无外部依赖、数据只请求同源 127.0.0.1 */
const $ = (id) => document.getElementById(id);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = (v) => String(v == null ? "" : v).replaceAll(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const now = () => new Date().toISOString();
const isoAfter = (hours) => new Date(Date.now() + hours * 3600000).toISOString().slice(0, 19);

const S = {
  view: "dashboard", jobs: [], apps: [], metrics: null, profile: null, blacklist: [], opter: { items: [], closure: null },
  dedlines: { items: [], review: {} }, events: { items: [], state: null }, sync: [], fills: [], loading: true, syncMsg: "", jobFilter: "all",
};

const STAT_TXT = {
  new: "新建", matched: "≥70 已匹配", skipped: "分数不足已丢弃", blacklisted: "黑名单", hard_rejected: "硬过滤不符",
  confirmed: "H1 已确认", submitted: "已投递", replied: "HR 已回复", interview: "面试", offer: "Offer",
  rejected: "已拒", withdrawn: "已撤回", expired: "已过期",
};
const APP_TXT = { new: "新建", matched: "待 H1 确认", confirmed: "已确认 · 待投递", submitted: "已投递", replied: "HR 已回复", interview: "面试中", offer: "Offer", rejected: "已拒", withdrawn: "已撤回", expired: "已过期" };
const CH_TXT = { main: "网申主渠道", suppliment: "平台补充", experient: "实验 P4", manual: "手动" };
const TOOL_TXT = { "form-pilot": "form-pilot", get_jobs: "get_jobs", jobs_autoDeliver: "jobs_autoDeliver", manual: "手动" };
const APP_DEF = { new: ["matched", "withdrawn"], matched: ["confirmed", "expired", "withdrawn"], confirmed: ["submitted", "expired", "withdrawn"], submitted: ["replied", "rejected", "expired", "withdrawn"], replied: ["interview", "offer", "rejected", "withdrawn", "expired"], interview: ["offer", "rejected", "withdrawn", "expired"], offer: [], rejected: [], withdrawn: [], expired: [] };
const JOB_TXT = { new: "新采集", matched: "≥70 待确认", skipped: "<70 已丢弃", blacklisted: "黑名单命中", hard_rejected: "硬过滤不符" };

function statClass(code) {
  if (["matched", "confirmed", "submitted", "interv", "interview", "offer"].includes(code)) return "ok";
  if (["skipped", "hard_rejected", "blacklisted", "rejected", "expired"].includes(code)) return "gray";
  if (["withdrawn"].includes(code)) return "warn";
  return "blue";
}
function badge(txt, cls) { return `<span class="badge ${cls || "gray"}">${esc(txt)}</span>`; }

async function getApi(url) {
  const r = await fetch(url, { cache: "no-store" });
  const j = await r.json();
  if (!j.ok) throw new Error(j.error || ("HTTP " + r.status));
  return j.data;
}
async function postApi(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const j = await r.json();
  if (!j.ok) throw new Error(j.error || ("HTTP " + r.status));
  return j.data;
}
function tost(msg, kind) {
  const el = $("toast"); if (!el) return;
  el.className = "toast" + (kind ? " " + kind : ""); el.textContent = msg; el.classList.remove("hide");
  tost._t = setTimeout(() => el.classList.add("hide"), 3600);
}
async function reload() {
  try {
    const [met, jobs, apps, bl, opt, dls, evs, sync, fills, prof] = await Promise.all([
      getApi("/api/metrics"), getApi("/api/jobs"), getApi("/api/apps"), getApi("/api/blacklist"), getApi("/api/opts"),
      getApi("/api/dedlines"), getApi("/api/events"), getApi("/api/sync"), getApi("/api/fills"), getApi("/api/profile"),
    ]);
    Opsect(S, { jobs, apps, bl, opter: opt, dedlines: dls, events: evs, sync: sync.items, fills: fills.items, profle: prof, met, loading: false });
    $("stateBadge").className = "badge ok"; $("stateBadge").textContent = "● 本地 API 正常";
    updateCounts(); updateSide(); renderView(); $("btnDemo").classList.toggle("hide", jobs.length > 0);
  } catch (e) { $("stateBadge").className = "badge bad"; $("stateBadge").textContent = "● API 异常"; tost(e.message, "bad"); }
}
function Opsect(target, src) {
  target.jobs = src.jobs; target.apps = src.apps; target.blacklist = src.bl; target.opts = src.opts; target.optClosure = src.closure;
  target.dedlines = src.dls; target.events = src.evs; target.riskState = src.state; target.syncLogs = src.sync; target.fills = src.fills; target.profile = src.prof;
  target.metrics = src.met;
  if (src.bl && src.bl.items) target.blacklist = src.bl.items;
  if (src.opt && src.opt.items) { target.opts = src.opt.items; target.optClosure = src.opt.closure; }
  if (src.dls && src.dls.items) target.dedlines = src.dls;
  if (src.evs && src.evs.items) { target.events = src.evs; target.riskState = src.evs.state; }
  if (src.sync && src.sync.items) { target.syncLogs = src.sync.items; target.profile = src.prof; }
  if (src.fills && src.fills.items) target.fills = src.fills.items;
  if (src.profile) target.profile = src.profile;
  if (src.bl && !src.bl.items) target.blacklist = src.bl;
  if (src.sync && !src.sync.items) target.syncLogs = src.sync;
  if (src.bl && src.bl.items) target.blacklist = src.bl.items;
}

/* The /api endpoints return different shapes; keep the state mapping explicit in reloadItems() */
async function reloadItems() {
  const met = await getApi("/api/metrics");
  const jobs = await getApi("/api/jobs");
  const apps = await getApi("/api/apps");
  const bl = await getApi("/api/blacklist");
  const opt = await getApi("/api/opts");
  const dls = await getApi("/api/dedlines");
  const evs = await getApi("/api/events");
  const sync = await getApi("/api/sync");
  const fills = await getApi("/api/fills");
  const prof = await getApi("/api/profile");
  S.profileRaw = await getApi("/api/profile/raw");
  S.metrics = met; S.jobs = jobs; S.apps = apps; S.blacklist = bl;
  S.opts = opt.items; S.optClosure = opt.closure; S.dedlines = dls; S.events = evs.items; S.riskState = evs.state;
  S.syncLogs = sync.items; S.fills = fills.items; S.profile = prof;
  S.platforms = await getApi("/api/platforms");
}
async function refreshAll() {
  try {
    await reloadItems();
    $("stateBadge").className = "badge ok"; $("stateBadge").textContent = "● 本地 API 正常";
    updateCounts(); updateSide(); renderView(); $("btnDemo").classList.toggle("hide", S.jobs.length > 0);
  } catch (e) { $("stateBadge").className = "badge bad"; $("stateBadge").textContent = "● API 异常"; tost(e.message, "bad"); }
}
function updateCounts() {
  $("cntJobs").textContent = S.jobs.length;
  $("cntH1").textContent = S.apps.filter(a => a.status === "matched").length;
  $("cntApps").textContent = S.apps.length;
  $("cntDl").textContent = (S.dedlines.review || {}).open || 0;
  $("cntOpt").textContent = S.opts.length;
  const h1 = $("cntH1"); if (h1) h1.classList.toggle("hide", !S.apps.some(a => a.status === "matched"));
}
function updateSide() {
  const p = S.profile || {}; const el = $("sideProfile"); if (!el) return;
  const name = p.name ? esc(p.name) : "未填写 profile";
  el.innerHTML = `<div><span class="dot"></span><b>${name}</b></div><div class="small muted">${p.exists ? ("profile v" + esc(p.version)) : "profile 未初始化"}</div>`;
  $("btnDemo").classList.toggle("hide", S.jobs.length > 0);
}

const VIEW_META = {
  dashboard: ["总览", "PRD v0.2 指标 G1–G9 · M0–M6 状态一屏掌握"],
  jobs: ["岗位池 · M1 / M2", "入池校验六字段 → 归一化去重 → 8 维等权打分 → ≥70 进 H1，<70 丢弃"],
  h1: ["H1 待确认", "人工勾选确认 · 默认不勾选即不投 · 核对岗位 / 公司 / 渠道 / 薪资 / 匹配理由"],
  apps: ["投递台账 · M5", "统一记录已提交投递与后续动作 · state machine · 同岗位同渠道唯一索引 + 跨渠道去重"],
  dedlines: ["网申截止日历 · M4", "招招截止表 CSV 导出或手动兜底 · 每周一 review · 不错的过任何截止日"],
  optimizations: ["优化台账 · M6", "现象（带数据）→ 假设 → 改动 → 生效日 → 结果 → 结论（保留 / 回滚 / 继续观察）"],
  sync: ["知识库同步 · M0 / §6", "profile.json 是单一事实源 · 三个生成器 · 写前备份 · sync_log 留痕 · 不改两端源码"],
  risk: ["风控与事件", "硬红线 G6：命中 limit_hit / captcha / ban_suspected → 全渠道停投 ≥72 小时"],
  blacklist: ["黑名单", "company / keyword / recruiter / job 四粒度 · 带原因 · 命中率 100% 拦截"],
  settings: ["设置与配置", "编辑 data/profile.json 单一事实源 · 评分权重 · 数据与运行信息"],
};

function renderView() {
  const meta = VIEW_META[S.view] || VIEW_META.dashboard;
  $("ptitel").textContent = meta[0]; $("psub").textContent = meta[1];
  $$(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === S.view));
  const root = $("view");
  const fns = { dashboard: vDashboard, jobs: vJobs, h1: vH1, apps: vApps, dedlines: vDedlines, optimizations: vOpt, sync: vSync, risk: vRisk, blacklist: vBlack, settings: vSettings };
  const fn = fns[S.view] || vDashboard;
  root.innerHTML = fn();
}

/* ------------- 总览 ------------- */
function metricCard(code, title, m, unitOverride) {
  const val = m.val; const has = val !== null && val !== undefined;
  const shown = has ? (code === "G1" ? Number(val).toFixed(2) : val) : "—";
  const unit = unitOverride || m.unit || "";
  const cls = !has ? "" : (m.on_target === true ? " ok" : " warn");
  const foot = code === "G1" ? "目标 ≤5 分钟/份 · 来自 H3 填表记录" : code === "G2" ? "目标 ≥95% · (自动填充−纠错)÷自动填充" : code === "G4" ? "目标 ≥纯手动基线 · 人工录 HR 回复" : code === "G3" ? (m.note || "") : code === "G6" ? ("红线 · 全时事件 " + m.all_events) : code === "G8" ? "目标 0 个目标不一致 · 最近同步状态" : (m.target !== null && m.target !== undefined ? ("目标 " + m.target + " " + unit) : "");
  return `<div class="card metric${cls}"><div class="code">${code}</div><div class="label">${title}</div><div class="val">${esc(shown)}<span>${esc(unit)}</span></div><div class="foot">${esc(foot)}</div></div>`;
}
function vDashboard() {
  const m = S.metrics || {}; const risk = m.risk || {}; const a = m.applications || {};
  const paused = risk.paused || (S.riskState || {}).paused;
  const riskHtml = paused
    ? `<div class="risk-banner paused"><div class="ico">⚠</div><div><b>全渠道停投中（G6 硬红线）</b>${esc(risk.reason || (S.riskState || {}).reason || "")} · 停投至 ${esc(risk.paused_until || (S.riskState || {}).paused_until || "—")}。不重试、不换 IP、不改参数重跑；72 小时后请人工评估。</div></div>`
    : `<div class="risk-banner"><div class="ico">🛡</div><div><b>风控闸门正常：当前无停投事件（G6 红线 = 0 次）</b>限速：BOSS ≤10/日 · 猎聘 ≤20/日 · 随机间隔 60–180 秒 · 单次 ≤30 分钟 · 仅 09:00–21:00。平台风控阈值不公开，以上是我方主动限制而不是对平台风控的精确描述。</div></div>`;
  const jb = m.jobs || {}; const jbs = jb.by_status || {};
  const appbs = a.by_status || {};
  const caps = (S.riskState || {}).platforms || {};
  const capHtml = Object.entries(caps).map(([p, c]) => `<div class="meter" style="margin:8px 0"><div style="width:64px"><b>${esc(p)}</b></div><div class="meter-bar constraint"><i style="width:${Math.max(4, c.used / c.cap * 100)}%"></i></div><div class="small muted" style="width:86px;text-align:right">今日 ${c.used} / ${c.cap}</div></div>`).join("");
  return `
    ${riskHtml}
    <div class="grid g-metrics">
      ${metricCard("G1", "网申单份人工工时", m.G1 || {})}
      ${metricCard("G2", "字段一次填对率", m.G2 || {})}
      ${metricCard("G3", "平台单次有效投递工时", m.G3 || {})}
      ${metricCard("G4", "HR 回复率", m.G4 || {})}
      ${metricCard("G5", "重复投递率", m.G5 || {})}
      ${metricCard("G6", "风控事件数（红线）", m.G6 || {})}
      ${metricCard("G7", "投递台账覆盖率", m.G7 || {})}
      ${metricCard("G8", "同步一致性", m.G8 || {})}
      ${metricCard("G9", "优化项闭环率", m.G9 || {})}
    </div>
    <div class="grid g-2" style="margin-top:16px">
      <div class="card">
        <div class="card-titel">岗位池与台账快照</div>
        <div class="card-sub">所有数据来自本地 SQLite 文件 · ${esc(m.generated_at || "")}</div>
        <div class="kv">
          <div class="k">岗位总数</div><div><b>${jb.total || 0}</b> · ${Object.entries(jbs).map(([k, v]) => `${esc(JOB_TXT[k] || k)} ${v}`).join(" · ") || "暂无"}</div>
          <div class="k">投递记录</div><div><b>${a.total || 0}</b> · ${Object.entries(appbs).map(([k, v]) => `${esc(APP_TXT[k] || k)} ${v}`).join(" · ") || "暂无"}</div>
          <div class="k">今日平台额度</div><div>${capHtml || "暂无"}</div>
          <div class="k">网申截止</div><div>开放 ${((m.dedlines || {}).open || 0)} 个 · 已过期 ${((m.dedlines || {}).overdued || 0)} 个</div>
          <div class="k">profile 版本</div><div class="mono">${esc(m.profile_version || "—")}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-titel">当前动作建议</div>
        <div class="card-sub">按 PRD 里程碑 P0 → P4 推进，上一阶段未达标不推进</div>
        ${nextActions().map(x => `<div class="list-row"><div class="list-main"><div class="list-titel">${esc(x[0])}</div><div class="list-sub">${esc(x[1])}</div></div>${x[2] ? `<button class="btn sm primary" onclick="gotoView('${x[2]}')">${esc(x[3] || "前往")}</button>` : ""}</div>`).join("")}
      </div>
    </div>`;
}
function nextActions() {
  const list = []; const j = S.jobs;
  if (!j.length) { list.push(["先初始化或载入演示数据", "编辑 data/profile.json 为真实资料；没有岗位时点击右上角「载入演示数据」体验界面（虚构样例）。", null]); }
  const h1 = S.apps.filter(a => a.status === "matched").length;
  if (h1) list.push(["有 " + h1 + " 个岗位等待 H1 人工勾选", "默认不勾选即不投；核对岗位、公司、渠道、薪资、匹配理由后再确认。", "h1", "去 H1"]); 
  const nev = S.apps.filter(a => ["confirmed", "submitted", "replied", "interview"].includes(a.status)).length;
  if (nev) list.push(["有 " + nev + " 条进行中的投递", "逐条填写/检查 next_action 与到期日；网申只填不提交：form-pilot 填表后由你本人点击提交。", "apps", "去台账"]);
  const risk = S.events.some(e => ["limit_hit", "captcha", "ban_suspected"].includes(e.type));
  if (!risk) list.push(["P3 前保持零风控事件", "任何 limit_hit / captcha / ban_suspected 会立刻触发全渠道停投 72 小时。优先推进主渠道网申。", "risk", "查看风控"]);
  if (!S.syncLogs || !S.syncLogs.length) list.push(["尚未同步知识库", "改 profile → 三个生成器（先 dry-run 预览）→ 人工导入 form-pilot → 启动 get_jobs 验证。", "sync", "去同步"]);
  return list.slice(0, 4);
}
function gotoView(v) { S.view = v; renderView(); }

/* ------------- 岗位池 ------------- */
function vJobs() {
  const filter = S.jobFilter || "all";
  const items = S.jobs.filter(j => filter === "all" ? true : filter === "discard" ? ["skipped", "hard_rejected"].includes(j.job_status) : j.job_status === filter);
  const fbtn = (k, t) => `<button class="btn sm ${filter === k ? "primary" : ""}" onclick="setJobFilter('${k}')">${t}</button>`;
  return `
    <div class="card">
      <div class="card-titel">岗位池 <span class="badge blue">${S.jobs.length} 条</span></div>
      <div class="card-sub">必修六字段：来源平台、公司、岗位名、城市、岗位链接、JD 全文；缺字段或重复岗位自动拒绝入池。</div>
      <div class="toolbar">${fbtn("all", "全部")} ${fbtn("matched", "≥70 待确认")} ${fbtn("discard", "丢弃/硬过滤")} ${fbtn("blacklisted", "黑名单")} <div class="grow"></div><button class="btn sm" onclick="scoreAll()">↻ 按当前 profile 重评全部</button></div>
      ${items.length ? items.map(jobCard).join("") : `<div class="emptey"><div class="big">▤</div>岗位池为空。展开下方表单手动添加，或批量导入 CSV。</div>`}
    </div>
    <details class="card" ${S.jobs.length ? "" : "open"}>
      <summary style="cursor:pointer;font-weight:700">＋ 添加岗位 / 批量导入 CSV</summary>
      <div class="form-grid" style="margin-top:12px">
        <div class="field"><label>来源平台 source_platform *</label><input class="input" id="f-source" placeholder="官网 / 校招官网 / 招招截止表 / BOSS / 猎聘"></div>
        <div class="field"><label>公司 company *</label><input class="input" id="f-company" placeholder="公司全名"></div>
        <div class="field"><label>岗位名 title *</label><input class="input" id="f-title" placeholder="如：前端开发工程师"></div>
        <div class="field"><label>城市 city *</label><input class="input" id="f-city" placeholder="上海"></div>
        <div class="field"><label>薪资范围 salary_range</label><input class="input" id="f-salary" placeholder="15-25K"></div>
        <div class="field"><label>岗位链接 job_url *</label><input class="input" id="f-url" placeholder="https://…"></div>
        <div class="field span2"><label>JD 全文 jd_text *（打分输入，不得为空）</label><textarea class="input" id="f-jd" placeholder="粘贴岗位职责 / 任职要求全文"></textarea></div>
      </div>
      <div class="form-actions"><button class="btn primary" onclick="addJob(event)">入池并评分</button><span class="small muted">入池后立即按 profile 8 维等权打分；≥70 自动进入 H1 待确认（不投递）</span></div>
      <div class="field" style="margin-top:16px"><label>CSV 批量导入（表头支持中英文：source_platform, company, title, city, salary_range, job_url, jd_text）</label><textarea class="input" id="csv-jobs" placeholder="source_platform,company,title,city,salary_range,job_url,jd_text&#10;官网,某某公司,前端开发工程师,上海,15-25K,https://…,岗位职责全文…"></textarea></div>
      <div class="form-actions"><button class="btn" onclick="importJobsCsv()">导入 CSV</button><span class="small muted">重复岗位按 公司+岗位名+城市 与 JD 指纹去重，只保留 1 条</span></div>
    </details>`;
}
function jobCard(j) {
  const sc = j.match_score || 0; const cls = sc >= 70 ? "hi" : sc > 0 ? "mid" : "lo";
  const dims = (j.scoring && j.scoring.dims) || {};
  const dimHtml = Object.values(dims).map(d => `<span class="dim ${d.score >= .8 ? "hi" : d.score < .6 ? "lo" : ""};title="${esc(d.reason)}"` + `>${esc(d.label || "")} ${d.score}</span>`).join("");
  const stCls = j.job_status === "matched" ? "ok" : j.job_status === "skipped" ? "gray" : j.job_status === "blacklisted" || j.job_status === "hard_rejected" ? "bad" : "blue";
  return `<div class="job-card">
    <div class="job-score"><div class="num ${cls}">${sc || "—"}</div><div class="cap">/ 100</div></div>
    <div class="job-main">
      <div class="job-head"><b>${esc(j.title)}</b><span class="muted">${esc(j.company)}</span>${badge(JOB_TXT[j.job_status] || j.job_status, stCls)}<span class="tag">${esc(j.source_platform)}</span><span class="tag">${esc(j.city)}</span>${j.salary_range ? `<span class="tag">${esc(j.salary_range)}</span>` : ""}</div>
      <div class="job-meta">#${j.id} · 首次采集 ${esc(j.first_seen_at || "")} · <a href="${esc(j.job_url)}" target="_blank">岗位链接</a></div>
      <div class="reason">${esc(j.match_reason || "尚未评分")}</div>
      ${dimHtml ? `<div class="dim-grid">${dimHtml}</div>` : ""}
    </div>
    <div class="job-actions"><button class="btn sm" onclick="rescoring(${j.id})">重新评分</button>${j.app_id ? `<button class="btn sm ghast" onclick="gotoView('apps')">记录 #${j.app_id}</button>` : ""}</div>
  </div>`;
}
function setJobFilter(k) { S.jobFilter = k; renderView(); }
async function addJob(ev) {
  ev.preventDefault();
  const body = { source_platform: $("f-source").value, company: $("f-company").value, title: $("f-title").value, city: $("f-city").value, salary_range: $("f-salary").value, job_url: $("f-url").value, jd_text: $("f-jd").value };
  try {
    const res = await postApi("/api/jobs", body);
    if (res.duplicate) tost("重复岗位已去重：" + (res.message || ""), ""); else tost(`已入池并评分 ${res.match_score} 分（${JOB_TXT[res.job_status] || res.job_status}）`, "ok");
    await refreshAll();
  } catch (e) { tost(e.message, "bad"); }
}
async function importJobsCsv() {
  try { const res = await postApi("/api/jobs/import-csv", { text: $("csv-jobs").value }); tost(`导入完成：新增 ${res.inserted} · 去重 ${res.duplicate} · 失败 ${res.failed}`, res.failed ? "" : "ok"); await refreshAll(); }
  catch (e) { tost(e.message, "bad"); }
}
async function scoreAll() { try { const r = await postApi("/api/jobs/score-all", {}); tost(`已重评 ${r.total} 个岗位`, "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function rescoring(id) { try { await postApi("/api/jobs/score-all", {}); tost("已按当前 profile 重评", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

/* ------------- H1 待确认 ------------- */
function vH1() {
  const items = S.apps.filter(a => a.status === "matched");
  if (!items.length) return `<div class="card"><div class="emptey"><div class="big">☑</div>暂无待确认岗位。岗位池中 ≥70 分的自动进入这里；默认不勾选即不投。</div></div>`;
  return `<div class="card" style="background:#fffaf0;border-color:#f2dfba">
      <div class="card-titel">H1 人工检查点</div>
      <div class="small" style="color:#6b4d1f">默认不勾选即不投。请核对岗位、公司、渠道、薪资、匹配理由；命中限流立即全停。确认后仅流转到“已确认 · 待投递”，不会自动提交任何表单。</div>
    </div>
    <div style="margin-top:12px">${items.map(a => {
      const j = S.jobs.find(x => x.id === a.job_id) || {};
      const dims = (j.scoring && j.scoring.dims) || {};
      return `<div class="h1-item">
        <input type="checkbox" class="h1-check" value="${a.id}" onchange="updateH1Bar()">
        <div class="h1-body">
          <div class="job-head"><b>${esc(a.title || j.title)}</b><span class="muted">${esc(a.company || j.company)}</span>${badge("主渠道 · form-pilot", "blue")}${badge("记录 #" + a.id, "gray")}</div>
          <div class="job-meta">${esc(a.source_platform || j.source_platform || "")} · ${esc(a.city || j.city || "")} · ${esc(a.salary_range || j.salary_range || "薪资未写")} · 匹配分 <b>${j.match_score || "—"}</b> · <a href="${esc(j.job_url || "#")}" target="_blank">岗位链接</a></div>
          <div class="reason">${esc(j.match_reason || "")}</div>
          <div class="dim-grid" style="margin-top:6px">${Object.values(dims).map(d => `<span class="dim ${d.score >= .8 ? "hi" : d.score < .6 ? "lo" : ""};title="${esc(d.reason)}"` + `>${esc(d.label || "")} ${d.score}</span>`).join("")}</div>
          <div class="small muted" style="margin-top:6px">下一步：${esc(a.next_action || "—")} · 到期 ${esc(a.next_action_due || "—")}</div>
        </div>
      </div>`;
    }).join("")}</div>
    <div class="sticky-bar"><div class="info" id="h1Bar">已勾选 <b>0</b> / ${items.length} · 未勾选不会投递</div><button class="btn primary" onclick="confirmH1()">确认勾选 → 进入待投递</button></div>`;
}
function updateH1Bar() {
  const n = $$(".h1-check").filter(c => c.checked).length; const bar = $("h1Bar"); if (bar) bar.innerHTML = `已勾选 <b>${n}</b> / ${$$(".h1-check").length} · 未勾选不会投递`;
}
function confirmH1() {
  const ids = $$(".h1-check").filter(c => c.checked).map(c => Number(c.value));
  if (!ids.length) { tost("未勾选任何岗位：默认不勾选即不投", ""); return; }
  openModal({
    title: `确认 ${ids.length} 个岗位进入待投递`,
    sub: "H1 已人工勾选确认。确认后仅进入“已确认 · 待投递”，下一步由你打开网申页用 form-pilot 填表；提交必须由你本人点击。",
    body: `<div class="form-grid"><div class="field span2"><label>下一步动作 next_action *</label><input class="input" id="m-next" value="用 form-pilot 的 Preview and fill 填表，H3 逐字段核对后由本人点击提交"></div><div class="field"><label>下一步到期 next_action_due *</label><input class="input" id="m-due" value="${esc(isoAfter(72))}"></div></div>`,
    submitText: "确认并流转", onSubmit: async () => {
      const next = $("m-next").value, due = $("m-due").value;
      for (const id of ids) await postApi(`/api/apps/${id}/transition`, { status: "confirmed", next_action: next, next_action_due: due });
      tost(`已确认 ${ids.length} 个岗位（仅确认，不会自动提交）`, "ok"); closeModal(); await refreshAll(); S.view = "apps"; renderView();
    }
  });
}

/* ------------- 投递台账 ------------- */
function vApps() {
  if (!S.apps.length) return `<div class="card"><div class="emptey"><div class="big">▣</div>暂无投递记录。岗位评分 ≥70 会自动建立 H1 待确认记录。</div></div>`;
  return `<div class="card">
    <div class="card-titel">投递台账 <span class="badge blue">${S.apps.length} 条</span></div>
    <div class="card-sub">状态机：new → matched → confirmed → submitted → replIed → interview → offer / rejected / withdrawn / expired。HR 消息人工回复；已提交以人工点击为准。</div>
    <div class="table-wrap"><table class="tbl">
      <tr><th>岗位 / 公司</th><th>渠道 / 工具</th><th>状态</th><th>下一步</th><th>提交 / HR 回复</th><th></th></tr>
      ${S.apps.map(a => `<tr>
        <td><div class="titel-cell">${esc(a.title)}</div><div class="sub-cell">${esc(a.company)} · ${esc(a.city || "")} · 匹配 ${a.match_score || "—"}</div></td>
        <td><span class="tag ${a.channel === "main" ? "blue" : ""}">${esc(CH_TXT[a.channel] || a.channel)}</span><div class="sub-cell">${esc(TOOL_TXT[a.tool] || a.tool)}</div></td>
        <td>${badge(APP_TXT[a.status] || a.status, statClass(a.status))}</td>
        <td><div>${esc(a.next_action || "—")}</div><div class="sub-cell">${a.next_action_due ? ("到期 " + esc(a.next_action_due)) : ""}</div></td>
        <td class="small">${a.submitted_at ? ("提交 " + esc(a.submitted_at) + (a.submitted_by ? " · " + esc(a.submitted_by) : "")) : "<span class='muted'>未提交</span>"}${a.hr_replied_at ? "<br>回复 " + esc(a.hr_replied_at) : ""}</td>
        <td><button class="btn sm" onclick="appModal(${a.id})">流转 / 编辑</button></td>
      </tr>`).join("")}
    </table></div>
  </div>`;
}
function appModal(id) {
  const a = S.apps.find(x => x.id === id); if (!a) return;
  const allowed = APP_DEF[a.status] || []; const opt = [a.status, ...allowed];
  const labels = opt.map(s => `<option value="${s}">${esc(APP_TXT[s] || s)}${s === a.status ? "（当前）" : ""}</option>`).join("");
  openModal({
    title: `投递记录 #${a.id} · ${a.title}`,
    sub: `${a.company} · ${CH_TXT[a.channel] || a.channel} · 当前状态 ${APP_TXT[a.status] || a.status}`,
    body: `<div class="form-grid">
      <div class="field"><label>流转到状态 status *</label><select class="input" id="m-status">${labels}</select></div>
      <div class="field"><label>submitted_by（主渠道提交必须是 human）</label><select class="input" id="m-by"><option value="human">human（本人）</option><option value="script">script（仅平台补充可用于回写）</option></select></div>
      <div class="field span2"><label>下一步动作 next_action（进行中状态必填）</label><input class="input" id="m-next" value="${esc(a.next_action || "查看 HR 回复并安排下一步")}"></div>
      <div class="field"><label>下一步到期 next_action_due</label><input class="input" id="m-due" value="${esc(a.next_action_due || isoAfter(72))}"></div>
      <div class="field"><label>HR 回复时间 hr_replied_at（人工记录，可留空）</label><input class="input" id="m-reply" value="${esc(a.hr_replied_at || "")}" placeholder="如 2027-01-02T18:00:00+08:00"></div>
      <div class="field span2"><label>实际发送的招呼语 greting_text（H2 逐条审核 / 改写；只允许同一事实的不同表达）</label><textarea class="input" id="m-greting">${esc(a.greting_text || "")}</textarea></div>
      <div class="field"><label>使用的简历版本 resum_version</label><input class="input" id="m-resume" value="${esc(a.resume_version || "")}" placeholder="resume_base"></div>
      <div class="field"><label>备注 notes</label><input class="input" id="m-notes" value="${esc(a.notes || "")}"></div>
    </div>
    <div class="small muted" style="margin-top:10px">${a.channel === "main" ? "主渠道网申只填不提交：form-pilot 完成填表后由你本人核对并点提交，再在这里流转为 submitted（submitted_by=human）。" : "平台补充渠道只有 get_jobs 限速投递，每次提交前先过风控闸门；默认不勾选即不投。"}</div>`,
    submitText: "保存流转", onSubmit: async () => {
      const status = $("m-status").value;
      const fields = { next_action: $("m-next").value, next_action_due: $("m-due").value, hr_replied_at: $("m-reply").value, greting_text: $("m-greting").value, resum_version: $("m-resume").value, notes: $("m-notes").value, submitted_by: $("m-by").value };
      if (status === a.status) await postApi(`/api/apps/${a.id}/update`, fields);
      else await postApi(`/api/apps/${a.id}/transition`, Object.assign({ status }, fields));
      tost("已保存投递记录 #" + a.id, "ok"); closeModal(); await refreshAll();
    }
  });
}

/* ------------- 截止日历 ------------- */
function vDedlines() {
  const d = S.dedlines || { items: [], review: {} }; const rev = d.review || {};
  return `<div class="card">
      <div class="card-titel">截止日历 <span class="badge ${rev.overdued ? "bad" : "ok"}">开放 ${rev.open || 0} · 已过期 ${rev.overdued || 0}</span></div>
      <div class="card-sub">最近 review：${esc(rev.last_reviewed_at || "尚未 review")} · 每周一完成一次 review；招招仅作截止表数据源，启动后确认云同步关闭，自动投递/验证码/语音/云同步一律停用。</div>
      <div class="toolbar"><button class="btn sm" onclick="markReviewed()">✓ 标记本周已 review</button></div>
      ${d.items.length ? d.items.map(x => `<div class="list-row"><div class="list-main"><div class="list-titel">${esc(x.company)} ${x.title ? "· " + esc(x.title) : ""} ${x.dedline_date < now().slice(0, 10) && x.status === "open" ? badge("已过期", "bad") : badge(x.status === "open" ? "开放" : x.status, x.status === "open" ? "blue" : "gray")}</div><div class="list-sub">截止 ${esc(x.dedline_date)} · 来源 ${esc(x.source || "—")} · ${x.link ? `<a href="${esc(x.link)}" target="_blank">链接</a>` : ""} ${x.notes ? "· " + esc(x.notes) : ""}</div></div><button class="btn sm danger" onclick="removeDl(${x.id})">删除</button></div>`).join("") : `<div class="emptey"><div class="big">▦</div>暂无截止日记录。手动添加或导入 CSV。</div>`}
    </div>
    <div class="card">
      <div class="card-titel">新增截止日 / 导入 CSV</div>
      <div class="form-grid" style="margin-top:10px">
        <div class="field"><label>公司 *</label><input class="input" id="d-company"></div>
        <div class="field"><label>岗位</label><input class="input" id="d-title"></div>
        <div class="field"><label>截止日期 dedline_date *</label><input class="input" id="d-date" placeholder="2027-01-15"></div>
        <div class="field"><label>岗位链接 link</label><input class="input" id="d-link"></div>
        <div class="field"><label>来源 source</label><input class="input" id="d-source" placeholder="招招截止表 / 手动"></div>
        <div class="field"><label>备注 notes</label><input class="input" id="d-notes"></div>
      </div>
      <div class="form-actions"><button class="btn primary" onclick="addDl()">加入日历</button><span class="small muted">已给出截止日的岗位 100% 入历</span></div>
      <div class="field" style="margin-top:14px"><label>CSV（表头：company,title,dedline_date,status,link,source,notes）</label><textarea class="input" id="csv-dl" placeholder="company,title,dedline_date,link&#10;某某公司,前端开发工程师,2027-01-15,https://…"></textarea></div>
      <div class="form-actions"><button class="btn" onclick="importDlCsv()">导入 CSV</button></div>
    </div>`;
}
async function addDl() { try { await postApi("/api/dedlines", { company: $("d-company").value, title: $("d-title").value, dedline_date: $("d-date").value, link: $("d-link").value, source: $("d-source").value || "手动", notes: $("d-notes").value }); tost("已加入截止日历", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function importDlCsv() { try { const r = await postApi("/api/dedlines/import-csv", { text: $("csv-dl").value }); tost(`导入截止日：${r.inserted} 条，失败 ${r.failed}`, r.failed ? "" : "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function removeDl(id) { try { await postApi("/api/dedlines/remove", { id }); tost("已删除", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function markReviewed() { try { const r = await postApi("/api/dedlines/review", {}); tost("已完成本周 review", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

/* ------------- 优化台账 ------------- */
function vOpt() {
  const c = S.optClosure || {};
  return `<div class="card">
      <div class="card-titel">优化台账 <span class="badge ${c.on_target ? "ok" : "warn"}">闭环率 ${c.rate === null || c.rate === undefined ? "—" : c.rate + "%"} · 目标 ≥80%</span></div>
      <div class="card-sub">${c.total || 0} 条 · 已写结论 ${c.closed || 0} 条。每次尽量只改一个变量；结论未验证前不把改动写成收益；不得触碰 get_jobs / form-pilot 源码。</div>
      ${S.opts.length ? S.opts.map(o => `<div class="list-row" style="align-items:flex-start"><div class="list-main">
          <div class="list-titel">#${o.id} · ${esc(o.phenomenon)} ${o.conclusion ? badge(o.conclusion, o.conclusion === "回滚" ? "warn" : "ok") : badge("待结论", "gray")}</div>
          <div class="list-sub">假设：${esc(o.hypothesis || "—")} · 改动：${esc(o.change_desc || "—")} · 落点：${esc(o.change_target || "—")} · 生效日：${esc(o.effective_date || "—")}</div>
          <div class="list-sub">结果：${esc(o.result || "—")}</div>
          ${!o.conclusion ? `<div class="toolbar" style="margin-top:8px;margin-bottom:0"><input class="input" style="flex:1" id="res-${o.id}" placeholder="下对比结果 result"><select class="input" style="width:122px" id="con-${o.id}"><option value="继续观察">继续观察</option><option value="保留">保留</option><option value="回滚">回滚</option></select><button class="btn sm primary" onclick="closeOpt(${o.id})">写结论</button></div>` : ""}
        </div></div>`).join("") : `<div class="emptey"><div class="big">◈</div>暂无优化项。每周复盘时把「感觉没效果」写成可复盘的实验。</div>`}
    </div>
    <div class="card">
      <div class="card-titel">新增优化项</div>
      <div class="form-grid" style="margin-top:10px">
        <div class="field span2"><label>现象 phenomenon *（必须带数据）</label><input class="input" id="o-pheno" placeholder="如：猎聘投递 40 个，回复 1 个"></div>
        <div class="field"><label>假设 hypothesis</label><input class="input" id="o-hypo"></div>
        <div class="field"><label>落点 change_target</label><input class="input" id="o-target" placeholder="profile.json.greting / boss_config.sayHi / M2 权重"></div>
        <div class="field span2"><label>改了什么 change_desc</label><input class="input" id="o-desc"></div>
        <div class="field"><label>生效日 effective_date</label><input class="input" id="o-date" value="${esc(now().slice(0, 10))}"></div>
        <div class="field"><label>结论 conclusion（可留空=继续观察）</label><select class="input" id="o-con"><option value="">留空（待下周结果）</option><option value="继续观察">继续观察</option><option value="保留">保留</option><option value="回滚">回滚</option></select></div>
      </div>
      <div class="form-actions"><button class="btn primary" onclick="addOpt()">记录优化项</button></div>
    </div>`;
}
async function addOpt() { try { await postApi("/api/opts", { phenomenon: $("o-pheno").value, hypothesis: $("o-hypo").value, change_desc: $("o-desc").value, change_target: $("o-target").value, effective_date: $("o-date").value, conclusion: $("o-con").value }); tost("已记录优化项", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function closeOpt(id) { try { await postApi(`/api/opts/${id}`, { result: $("res-" + id).value, conclusion: $("con-" + id).value }); tost("已写入结论", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

/* ------------- 同步中心 ------------- */
function vSync() {
  const p = S.profile || {}; const logs = S.syncLogs || [];
  return `<div class="grid g-2">
      <div class="card">
        <div class="card-titel">M0 单一事实源 · profile.json</div>
        <div class="card-sub">改一处 → 三个生成器 → 两端一致 ≤2 分钟（G8）</div>
        <div class="profile-box">
          <div class="kv">
            <div class="k">文件</div><div class="mono">${esc(p.path || "data/profile.json")}</div>
            <div class="k">状态</div><div>${p.valid ? badge("合法 JSON", "ok") : badge("需初始化", "warn")}</div>
            <div class="k">内容版本</div><div class="mono">${esc(p.version || "—")}</div>
            <div class="k">姓名 / 联系方式</div><div>${esc(p.name || "未填")} · ${p.has_contact ? "已有联系信息" : "未填联系方式"}</div>
            <div class="k">求职意向</div><div>${esc(((p.intention || {}).role) || "未填")} · ${esc(((p.intention || {}).expected_salary) || "薪资未填")} · ${esc((((p.intention || {}).locations) || []).join(" / ") || "城市未填")}</div>
            <div class="k">内容计数</div><div>教育 ${(((p.counts || {}).education) || 0)} · 经历 ${(((p.counts || {}).experience) || 0)} · 项目 ${(((p.counts || {}).projects) || 0)} · 技能 ${(((p.counts || {}).skills) || 0)}</div>
            <div class="k">intro / greting</div><div>${p.has_intro ? badge("已填", "ok") : badge("未填", "warn")} ${p.has_greeting ? badge("已填", "ok") : badge("未填", "warn")}</div>
            <div class="k">高敏字段</div><div>${p.has_sensitive ? badge("含 S3 · 只进 form-pilot", "ok") : badge("无 S3 数据", "gray")}</div>
          </div>
        </div>
        <div class="small muted" style="margin-top:10px">隐私红线：profile.json 本地保存并加入 .gitignore；S3（家庭/证件号/户籍/档案）只进 form-pilot；S2（手机/邮箱/微信/地址）不写入 get_jobs；只有 S1（intro / greting / 意愿）可分发给两端。</div>
      </div>
      <div class="card">
        <div class="card-titel">三个生成器（只生成 + 导入，不改两端源码）</div>
        <div class="card-sub">默认 dry-run 只写 out/ 并记 sync_log；get_jobs 需先在其目录运行 gradlew.bat bootRun（REST 127.0.0.1:9527）</div>
        <div class="list-row"><div class="list-main"><div class="list-titel">gen_formpilot.py → form-pilot 备份</div><div class="list-sub">formpilot-backup v1 信封 · 含 S3 高敏字段 · 生成后由你在扩展内导入</div></div><button class="btn sm" onclick="runSync('form-pilot', true)">生成 form-pilot 备份</button></div>
        <div class="list-row"><div class="list-main"><div class="list-titel">gen_resume.py → 简历 HTML / JPG 来源</div><div class="list-sub">out/resume_base.html（可打印 PDF）· 记录到 resumes 表</div></div><button class="btn sm" onclick="runSync('resume', true)">生成简历</button></div>
        <div class="list-row"><div class="list-main"><div class="list-titel">gen_getjobs.py → ai.introduce / boss_config.sayHi / 黑名单</div><div class="list-sub">dry-run 只生成载荷；write 经 REST 写并回读校验</div></div><div style="display:flex;gap:6px"><button class="btn sm" onclick="runSync('get_jobs', true)">get_jobs 预检</button><button class="btn sm primary" onclick="runSync('get_jobs', false)">写入 get_jobs</button></div></div>
        ${S.syncMsg ? `<div class="pre" style="margin-top:10px">${esc(S.syncMsg)}</div>` : ""}
        <div class="small muted" style="margin-top:12px">命令行等价：<span class="mono">python scripts/gen_formpilot.py</span> · <span class="mono">python scripts/gen_resume.py</span> · <span class="mono">python scripts/gen_getjobs.py --write</span></div>
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <div class="card-titel">sync_log 同步留痕</div>
      ${logs.length ? `<div class="table-wrap"><table class="tbl"><tr><th>时间</th><th>脚本</th><th>目标</th><th>状态</th><th>profile 版本</th><th>备注</th></tr>${logs.slice(0, 20).map(l => `<tr><td class="small">${esc(l.ts)}</td><td class="mono">${esc(l.script)}</td><td>${esc(l.target)}</td><td>${badge(l.status, l.status === "成功" || l.status === "已生成" || l.status === "dry-run" ? "ok" : "bad")}</td><td class="mono">${esc(l.profile_version)}</td><td class="small">${esc(l.note || "")}${l.backup_path ? "<br>备份：" + esc(l.backup_path) : ""}</td></tr>`).join("")}</table></div>` : `<div class="emptey">尚无同步记录。先生成一份 form-pilot 备份或简历。</div>`}
    </div>`;
}
async function runSync(target, dry) {
  S.syncMsg = "执行中…"; renderView();
  try { const r = await postApi("/api/sync/run", { target, dry_run: dry }); S.syncMsg = (r.results || []).map(x => `✓ ${x.target}：${x.note || ""}`).join("\n"); tost("同步任务完成", "ok"); await refreshAll(); }
  catch (e) { S.syncMsg = "失败：" + e.message; tost(e.message, "bad"); await refreshAll(); renderView(); }
}

/* ------------- 风控 ------------- */
function vRisk() {
  const ev = S.events || []; const st = S.riskState || {}; const plats = st.platforms || {}; const lim = st.limits || {};
  const paused = st.paused;
  return `${paused ? `<div class="risk-banner paused"><div class="ico">⚠</div><div><b>全渠道停投中 · 停投至 ${esc(st.paused_until || "—")}</b>${esc(st.reason || "")}</div></div>` : `<div class="risk-banner"><div class="ico">🛡</div><div><b>闸门正常 · 零风控事件</b>仅使用 BOSS + 猎聘（智联/51job/拉勾已停止维护，不投入）；不换 IP、不用代理、不改 UA。</div></div>`}
    <div class="grid g-2">
      <div class="card"><div class="card-titel">今日平台额度与限速</div><div class="card-sub">平台风控阈值不公开；以下是我方主动取更低值的限速（基于公开资料与社区反馈的推断）</div>
        ${Object.entries(plats).map(([p, c]) => `<div class="meter" style="margin:11px 0"><div style="width:58px"><b>${esc(p)}</b></div><div class="meter-bar constraint"><i style="width:${c.used ? Math.round(c.used / c.cap * 100) : 2}%"></i></div><div class="small muted" style="width:96px;text-align:right">今日 ${c.used} / ${c.cap}</div></div>`).join("")}
        <div class="kv" style="margin-top:10px"><div class="k">随机投递间隔</div><div>${lim.interval_min || 60}–${lim.interval_max || 180} 秒（禁用固定间隔）</div><div class="k">单次运行上限</div><div>${Math.round((lim.run_max_seconds || 1800) / 60)} 分钟，之后强制冷却</div><div class="k">活跃时段</div><div>0${lim.active_start || 9}:00–${lim.active_end || 21}:00，禁深夜投递</div><div class="k">重复沟通</div><div>boss_config.allowRepeatChat 默认关闭；waitTime 不调低</div></div>
      </div>
      <div class="card"><div class="card-titel">记录事件 / 风控自检</div><div class="card-sub">出现 limit_hit / captcha / ban_suspected 即触发 ≥72 小时全渠道停投；已发生的事件不删除，留作复盘</div>
        <div class="form-grid"><div class="field"><label>事件类型 type</label><select class="input" id="e-type"><option value="limit_hit">limit_hit 限流</option><option value="captcha">captcha 验证码</option><option value="ban_suspected">ban_suspected 疑似封号</option><option value="pause">pause 暂停</option><option value="error">error 其他错误</option></select></div><div class="field"><label>平台 platform</label><input class="input" id="e-plat" placeholder="BOSS / 猎聘 / form-pilot"></div><div class="field span2"><label>详情 detail（不得填 Cookie 或完整敏感信息）</label><input class="input" id="e-detail" placeholder="如：页面提示今日沟通次数已满"></div></div>
        <div class="form-actions"><button class="btn primary" onclick="addEvent()">记录事件</button><span class="small muted">记录后立即重算闸门</span></div>
      </div>
    </div>
    <div class="card" style="margin-top:16px"><div class="card-titel">事件流水</div>
      ${ev.length ? `<div class="table-wrap"><table class="tbl"><tr><th>时间</th><th>类型</th><th>平台</th><th>详情</th></tr>${ev.map(x => `<tr><td class="small">${esc(x.ts)}</td><td>${badge(x.type, ["limit_hit", "captcha", "ban_suspected"].includes(x.type) ? "bad" : x.type === "pause" ? "warn" : "gray")}</td><td>${esc(x.platform || "—")}</td><td class="small">${esc(x.detail || "")}</td></tr>`).join("")}</table></div>` : `<div class="emptey"><div class="big">⚠</div>暂无事件。G6 硬红线要求风控事件数 = 0。</div>`}
    </div>`;
}
async function addEvent() { try { await postApi("/api/events", { type: $("e-type").value, platform: $("e-plat").value, detail: $("e-detail").value }); tost("已记录事件并重算风控闸门", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

/* ------------- 黑名单 ------------- */
function vBlack() {
  return `<div class="card"><div class="card-titel">黑名单 <span class="badge blue">${S.blacklist.length} 条</span></div>
      <div class="card-sub">命中率 100% 拦截（company 按公司名包含；keyword / job 按岗位名 + JD；recruiter 需平台招聘者字段）。平台侧黑名单从本表同步（keyword → job）。</div>
      ${S.blacklist.length ? S.blacklist.map(x => `<div class="list-row"><div class="list-main"><div class="list-titel">${esc(x.value)} ${badge(x.type, x.type === "company" ? "bad" : x.type === "keyword" ? "warn" : "gray")}</div><div class="list-sub">原因：${esc(x.reason || "—")} · 加入 ${esc(x.created_at || "")}</div></div><button class="btn sm danger" onclick="removeBlack('${esc(x.type)}','${esc(x.value).replaceAll("'", "\\'")}')">移除</button></div>`).join("") : `<div class="emptey"><div class="big">⊘</div>暂无黑名单。</div>`}
    </div>
    <div class="card"><div class="card-titel">新增黑名单</div>
      <div class="form-grid" style="margin-top:10px"><div class="field"><label>类型 type</label><select class="input" id="b-type"><option value="company">company 公司</option><option value="keyword">keyword 关键词</option><option value="job">job 岗位</option><option value="recruiter">recruiter 招聘者</option></select></div><div class="field"><label>命中值 value *</label><input class="input" id="b-value"></div><div class="field span2"><label>原因 reason（带原因，便于 M6 复盘）</label><input class="input" id="b-reason"></div></div>
      <div class="form-actions"><button class="btn primary" onclick="addBlack()">加入黑名单</button><span class="small muted">grade：共享中心 / 外包 / 已招满 / HR 不适合作等</span></div>
    </div>`;
}
async function addBlack() { try { await postApi("/api/blacklist", { type: $("b-type").value, value: $("b-value").value, reason: $("b-reason").value }); tost("已加入黑名单", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }
async function removeBlack(type, value) { try { await postApi("/api/blacklist/remove", { type, value }); tost("已移除", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

/* ------------- 设置与配置 ------------- */
function vSettings() {
  const raw = S.profileRaw || {}; const p = S.profile || {}; const w = raw.weights || {};
  const dimTxt = Object.entries(w.weights || {}).filter(x => x[0] !== "experience").map(([k, v]) => `${esc(k)} = ${v}`).join(" · ");
  return `<div class="grid g-2">
    <div class="card"><div class="card-titel">个人资料 profile.json（单一事实源）</div>
      <div class="card-sub">本地文件：${esc(raw.path || "data/profile.json")} · 当前版本 <span class="mono">${esc(p.version || "—")}</span> · ${p.valid ? "JSON 合法" : "需填写"}</div>
      <div class="field"><label>直接编辑 JSON（保存前自动备份旧文件到 backups/profile-时间戳.json.bak）</label>
        <textarea class="input" id="set-profile-text" style="min-height:420px;font-family:Console,monotype;font-size:12px">${esc(raw.text || "{}")}</textarea></div>
      <div class="form-actions"><button class="btn primary" onclick="saveProfile(event)">保存 profile.json</button>
        <button class="btn" onclick="resetProfileText()">放弃修改并重载</button>
        <span class="small muted">修改后请到“知识库同步”重新生成，再按需重评岗位。</span></div>
    </div>
    <div class="card"><div class="card-titel">评分权重与运行配置</div>
      <div class="card-sub">M2 首版 8 维等权 · 阈值 ${esc(w.threshold || 70)} 分进 H1待确认</div>
      <div class="profil-box"><div class="kv">
        <div class="k">权重文件</div><div class="mono">config/scoring_weights.json</div>
        <div class="k">当前权重</div><div class="small">${dimTxt}</div>
        <div class="k">修改方法</div><div class="small">编辑该 JSON 后保存，回总览或岗位池执行“按当前 profile 重评全部”。</div>
      </div></div>
      <div class="section-h"><h3>数据与隐私</h3></div>
      <div class="kv">
        <div class="k">资料模板</div><div class="mono">${esc(raw.template || "config/profile.template.json")}</div>
        <div class="k">虚构示例</div><div class="mono">${esc(raw.example || "config/profile.example.json")}</div>
        <div class="k">数据库</div><div class="mono">data/job_finder.db（本地 SQLite）</div>
        <div class="k">运行服务</div><div>http://127.0.0.1:8765 · 只绑定本机 · 版本 0.1.6</div>
        <div class="k">桌面启动</div><div>桌面 Job_finder.exe 双击启动并打开浏览器控制台</div>
        <div class="k">隐私红线</div><div class="small">S3（家庭/证件号/户籍/档案）只进 form-pilot；S2（手机/邮箱/微信/地址）不同步 get_jobs；S1 可同步两端。</div>
      </div>
      <div class="small muted" style="margin-top:10px">提示：当前个人资料若为空，可先把 config/profile.example.json 的虚构示例结构参考后填入你的真实信息；不要把 profile.json 提交到 Git。</div>
    </div></div>${platformSettingsHtml()}`;
}
async function saveProfile(ev) {
  if (ev) ev.preventDefault();
  try { await postApi("/api/profile/raw", { text: $("set-profile-text").value }); tost("已保存 profile.json（旧文件已备份）", "ok"); await refreshAll(); }
  catch (e) { tost(e.message, "bad"); }
}
function resetProfileText() { var raw = S.profileRaw || {}; var el = $("set-profile-text"); if (el) el.value = raw.text || "{}"; }

function platformSettingsHtml() {
  const pf = S.platforms || { platforms: [], get_jobs: {} };
  const gj = pf.get_jobs || {};
  const head = `<div class="card" style="margin-top:16px"><div class="card-titel">平台账号与简历配置 · BOSS直聘 / 猎聘</div>
    <div class="card-sub">只保存非密配置；账号登录状态与 Cookie 只留在本机 get_jobs。不要在此填写密码、短信验证码或 Cookie。</div>
    <div class="${gj.ready ? "risk-banner" : "risk-banner paused"}"><div class="ico">⚙</div><div><b>${gj.ready ? "get_jobs 已初始化，可启动服务" : "get_jobs 尚未初始化（缺 db/getjobs.db）"}</b>${esc(gj.note || "")}<br>源码目录：<span class="mono">${esc(gj.root || "")}</span> · 本机状态：${gj.ready ? "就绪（gradlew.bat + getjobs.db 存在）" : "需先从 get_jobs 官方 Release 取得 getjobs.db 模板并放到 db/getjobs.db，再手动启动 get_jobs（gradlew.bat bootRun）；当前桌面 EXE 只一键启动 Job_finder 控制台"}</div></div>
  </div>`;
  const cards = (pf.platforms || []).map((c, i) => `<div class="card" style="margin-top:14px">
    <div class="card-titel">${esc(c.platform === "BOSS" ? "BOSS直聘" : "猎聘")} ${c.enabed ? badge("已启用", "ok") : badge("未启用", "gray")} ${c.platform === "猎聘" ? badge("仅微信扫码 · 需绑定微信", "blue") : badge("手机扫码登录", "blue")}</div>
    <div class="card-sub">${esc(c.login_note || "")} · 每日上限范围 0–${c.max_cap || c.daily_cap}（只能调低，不能调高）</div>
    <div class="form-grid">
      <div class="field"><label><input type="checkbox" id="pf-${i}-enabled" ${c.enabed ? "checked" : ""}> 启用该平台（默认不投递；启用也需 H1 勾选确认）</label></div>
      <div class="field"><label>每日上限 daily_cap（0–${c.max_cap || c.daily_cap}）</label><input class="input" id="pf-${i}-cap" type="number" min="0" max="${c.max_cap || c.daily_cap}" value="${esc(c.daily_cap)}"></div>
      <div class="field"><label>搜索关键词 keywords（逗号分隔；BOSS → boss_config.keywords，猎聘 → liepin_config.keywords）</label><input class="input" id="pf-${i}-keywords" value="${esc(c.keywords || "")}" placeholder="例如：前端开发, TypeScript"></div>
      <div class="field"><label>目标城市 city（逗号分隔可填多个；get_jobs 原生单选，同步时写入第一个城市，其余城市在 get_jobs 面板切换）</label><input class="input" id="pf-${i}-city" value="${esc(c.city || "")}" placeholder="上海 / 杭州"></div>
      <div class="field span2"><label>账号备注 account_note（例如平台账号昵称/绑定状态；不得写密码/Cookie）</label><input class="input" id="pf-${i}-note" value="${esc(c.account_note || "")}" placeholder="如：已绑定微信 / 用于手动确认账号"></div>
      <div class="field"><label><input type="checkbox" id="pf-${i}-allowrepeat" ${c.allow_repeat_chat ? "checked" : ""}> 允许对已沟通 HR 再次打招呼（默认关闭，开启增加举报风险）</label></div>
      ${c.platform === "BOSS" ? `<div class="field"><label><input type="checkbox" id="pf-${i}-sendimg" ${c.send_img_resume ? "checked" : ""}> 打招呼后附送图片简历 sendImgResume（需已上传 resumé.jpg 图片）</label></div>` : `<div class="field"><span class="tag gray">猎聘不附送图片简历</span></div>`}
      <div class="field span2"><label>简历文件路径 resumé_path（PDF/DOCX/DOC/TXT）</label><input class="input" id="pf-${i}-resume-path" value="${esc(c.resume_path || "")}"> <span class="small muted">当前：${c.resume_file && c.resume_file.exists ? badge("已就绪 " + c.resume_file.name + " " + Math.round(c.resume_file.size / 1024) + " KB", "ok") : badge("文件不存在", "warn")} ${esc(c.resume_path || "")}</span></div>
      ${c.platform === "BOSS" ? `<div class="field span2"><label>图片简历路径 resumé_image_path（JPG，供 get_jobs sendImgResume 使用）</label><input class="input" id="pf-${i}-image-path" value="${esc(c.resume_image_path || "")}"> <span class="small muted">当前：${c.resume_image_file && c.resume_image_file.exists ? badge("已就绪 " + c.resume_image_file.name + " " + Math.round(c.resume_image_file.size / 1024) + " KB", "ok") : badge("文件不存在", "warn")}</span></div>` : ""}
      <div class="field span2"><label>从本机选择并上传递加简历（PDF / DOCX / DOC / TXT，≤10 MiB）</label>
        <div style="display:flex;gap:8px;align-items:center"><input type="file" id="pf-${i}-resume-file" accept=".pdf,.docx,.doc,.txt" style="flex:1"><button class="btn sm" onclick="uploadResume(${i},'resume')">上传递加简历</button></div></div>
      ${c.platform === "BOSS" ? `<div class="field span2"><label>选择并上传图片简历（JPG / PNG，≤10 MiB；统一保存为 get_jobs 期望的 resumé.jpg）</label>
        <div style="display:flex;gap:8px;align-items:center"><input type="file" id="pf-${i}-image-file" accept="image/jpeg,image/png,.jpg,.jpeg,.png" style="flex:1"><button class="btn sm" onclick="uploadResume(${i},'image')">上传图片简历</button></div></div>` : ""}
    </div>
    <div class="form-actions"><button class="btn primary" onclick="savePlatform(${i})">保存 ${esc(c.platform)} 配置</button><span class="small muted">保存后到「知识库同步」执行 get_jobs 预检/写入，才会把关键词、城市（首个）与附件简历开关同步到 get_jobs 配置。</span></div>
  </div>`).join("");
  return head + cards + "</div>";
}

async function savePlatform(i) {
  const c = (S.platforms.platforms || [])[i]; if (!c) return;
  const body = {
    platform: c.platform,
    enabed: $("pf-" + i + "-enabled").checked,
    daily_cap: Number($("pf-" + i + "-cap").value),
    keywords: $("pf-" + i + "-keywords").value,
    city: $("pf-" + i + "-city").value,
    account_note: $("pf-" + i + "-note").value,
    allow_repeat_chat: $("pf-" + i + "-allowrepeat").checked,
    resum_path: $("pf-" + i + "-resume-path").value,
    resum_image_path: c.platform === "BOSS" ? $("pf-" + i + "-image-path").value : "",
  };
  if (c.platform === "BOSS") body.send_img_resume = $("pf-" + i + "-sendimg").checked;
  try { await postApi("/api/platforms/save", body); tost(c.platform + " 配置已保存", "ok"); await refreshAll(); }
  catch (e) { tost(e.message, "bad"); }
}

async function uploadResume(i, kind) {
  const input = $("pf-" + i + "-" + (kind === "resume" ? "resume-file" : "image-file"));
  const file = input && input.files ? input.files[0] : null;
  if (!file) { tost("请先选择一个文件再上传", ""); return; }
  try {
    const b64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const out = reader.result || reader.dataURL || reader;
        resolve(out);
      };
      reader.onerror = (err) => reject(err || new Error("读取文件失败"));
      try { reader.readAsDataURL(file); } catch (e1) { try { reader.readAsBinaryString(file); } catch (e2) { reject(e2); } }
    });
    let text = String(b64 || "");
    const cpos = text.indexOf(",");
    if (cpos >= 0) text = text.slice(cpos + 1);
    const res = await postApi("/api/platforms/resume-upload", { kind, filename: file.name, data_base64: text });
    tost("上传成功：" + res.path + "（" + Math.round(res.size / 1024) + " KB）", "ok");
    await refreshAll();
  } catch (e) { tost("上传失败：" + (e && e.message ? e.message : e), "bad"); }
}

/* ------------- 通用模态框 ------------- */
let modalSubmit = null;
function openModal(cfg) {
  modalSubmit = cfg.onSubmit;
  $("modalRoot").innerHTML = `<div class="modal-mask"><div class="modal"><h3>${esc(cfg.title)}</h3><div class="msub">${esc(cfg.sub || "")}</div><div id="modalBody">${cfg.body}</div><div class="mfoot"><button class="btn" onclick="JF.fastCloseModal()">取消</button><button class="btn primary" id="modalSubmitBtn">${esc(cfg.submitText || "确定")}</button></div></div></div>`;
  $("modalSubmitBtn").addEventListener("click", async () => {
    const btn = $("modalSubmitBtn"); if (btn.disabled) return; btn.disabled = true; btn.textContent = "处理中…";
  try { await modalSubmit(); } catch (e) { tost(e.message, "bad"); btn.disabled = false; btn.textContent = cfg.submitText || "确定"; }
  });
}
function closeModal() { modalSubmit = null; $("modalRoot").innerHTML = ""; }
async function seedDemo() { try { const r = await postApi("/api/demo/seed", {}); tost("已载入虚构演示数据", "ok"); await refreshAll(); } catch (e) { tost(e.message, "bad"); } }

window.JF = { addJob, importJobsCsv, scoreAll, rescoring, setJobFilter, confirmH1, updateH1Bar, appModal, addDl, importDlCsv, removeDl, markReviewed, addOpt, closeOpt, runSync, addEvent, addBlack, removeBlack, fastCloseModal: closeModal };
function gotoView(v) { S.view = v; renderView(); }
function Opsect() {}
function OpsTest(o) { return false; }
function Ops() {}
function gotoView(v) { S.view = v; renderView(); }
window.gotoView = gotoView;
window.setJobFilter = setJobFilter; window.addJob = addJob; window.importJobsCsv = importJobsCsv; window.scoreAll = scoreAll; window.rescoring = rescoring; window.confirmH1 = confirmH1; window.updateH1Bar = updateH1Bar; window.appModal = appModal; window.addDl = addDl; window.importDlCsv = importDlCsv; window.removeDl = removeDl; window.markReviewed = markReviewed; window.addOpt = addOpt; window.closeOpt = closeOpt; window.runSync = runSync; window.addEvent = addEvent; window.addBlack = addBlack; window.removeBlack = removeBlack; window.closeModal = closeModal; window.saveProfile = saveProfile; window.resetProfileText = resetProfileText;

$("nav").addEventListener("click", (e) => { const b = e.target.closest ? e.target.closest(".nav-item") : null; if (!b) return; S.view = b.dataset.view; renderView(); });
$("btnRefresh").addEventListener("click", () => { refreshAll(); });
$("btnDemo").addEventListener("click", () => { seedDemo(); });
reloadStart: {
  refreshAll();
  setInterval(refreshAll, 15000);
}
