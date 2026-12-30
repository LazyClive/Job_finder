# Job_finder 初代产品（v0.1.6）

按 `PRD.md`（v0.2）实现的求职投递自动化第一代可用产品：**网申为主渠道（只填不提交）· 平台限速补充 · 单一事实源 · 全本地数据**。

> 只做本地自研模块（M0/M1/M2/M4/M5/M6/§6 生成器/风控闸门），不修改 `get_jobs` / `form-pilot` 源码；默认不联网、不外发、不上传任何个人数据。

---

## 1. 一键启动

### 桌面一键启动（EXE）

桌面上的 `Job_finder.exe` 双击即可：自动确保本地服务 `http://127.0.0.1:8765` 已启动，并打开默认浏览器控制台。EXE 由 PyInstaller 打包，源码在 `scripts/desktop_launcher.py`，构建脚本 `scripts/_build_exe.py`；构建产物在 `dist/Job_finder.exe`（已忽略，不随 Git 上传）。运行依赖本机 `C:\Python312\python.exe` 与 `D:\DeepSeek_harness\Job_finder` 项目目录。

### 命令行启动

要求：Windows + 本机已安装 Python 3.12（`C:\Python312\python.exe`，仅使用内建库：`os.path / json / sqlite3 / http.server`），无需 npm/pip。

```bat
cd /d D:\DeepSeek_harness\Job_finder
run.bat init          :: 创建 data/profile.json（模板）与 data/job_finder.db
run.bat serve 8765    :: 启动本地控制台 + API：http://127.0.0.1:8765
```

首次打开控制台：库为空 → 点右上角 **「载入演示数据」** 体验（虚构样例，不写真实资料）；随后编辑 `data/profile.json` 为真实信息，并在「知识库同步」页生成/同步。

常用命令（等价 `cd src && python -m jobfinder <cmd>`）：

| 命令 | 作用 |
|---|---|
| `init` | 初始化数据库与空白 profile（不覆盖已有 profile） |
| `serve [port]` | 启动 API/前端（只绑定 127.0.0.1，默认 8765） |
| `score-all` | 按当前 profile 重新评估岗位池全部岗位 |
| `stats` | 输出 G1–G9 与台账指标 JSON |
| `seed-demo` | 仅在空库载入虚构演示岗位/截止日/优化项 |
| `sync [form-pilot\|resume\|get_jobs\|all] [--dry-run]` | 执行 §6 同步；默认 dry-run |
| `import-csv <file>` | 批量导入岗位 CSV |
| `profile` | 输出 profile 状态摘要（不含敏感原值） |

专项生成器：`python scripts/gen_formpilot.py`、`python scripts/gen_resume.py`、`python scripts/gen_getjobs.py [--write] [--base=http://127.0.0.1:9527]`。
自测：`python tests/test_jobfinder.py`（**51 项通过 / 0 失败**，覆盖去重、8 维评分、硬过滤、状态机、唯一索引、风控闸门、M6、§6 隐私分级）。

---

## 2. 目录结构（下载的上游项目都在下级目录）

```text
Job_finder/
  PRD.md                    需求源文件（未改）
  index.html                PRD 可视化（未改）
  README.md                 本说明
  .gitignore                敏感文件忽略规则
  run.bat                   Windows 启动包装
  config/
    profile.template.json   M0 空白模板（复制到 data/profile.json）
    profile.example.json    虚构样例（仅演示/测试；含虚构 S3，用于验证不进 get_jobs）
    scoping_weights.json    M2 8 维等权权重（各 1.0）与阈值 70
  data/                     运行期本地敏感目录（.gitignore；运行时生成）
    profile.json            ★ 个人单一事实源（请自己填写；不入库）
    job_finder.db           SQLite 本地库（运行时生成；不入库）
  src/jobfinder/            后端自研模块（M0/M1/M2/M4/M5/M6/同步/风控/服务）
  app/web/                  自研本地控制台（index.html / app.js / style.css）
  scripts/                  三个生成器 CLI + ...
  tests/test_jobfinder.py   自测（51 项）
  out/                      生成物（formpilot-backup.json / getjobs-sync.json / resume_base.html）
  backups/                  写前快照与同步前配置备份
  upstream/                 ★ 下载的上游项目（下级目录）
    get_jobs/               已通过 gitee 镜像取得的源码快照（commit 624d34e，2026-12-16，main；已移除 .git 元数据）
    SOURCES.md              上游客源、下载状态与不可达说明
```

`upstream/get_jobs` 仅作**上游客源参考 / 后续安装 get_jobs 本体**；Job_finder 不会启动、修改它，也不会读取其源码之外的运行数据。

---

## 3. 已实现的 PRD 能力对照

> 控制台左侧 **设置与配置**：可直接编辑个人 `data/profile.json`（保存前自动备份到 `backups/`），查看 8 维等权权重、阈值、数据路径与隐私红线。其他页面：总览、岗位池、H1 待确认、投递台账、截止日历、优化台账、知识库同步、风控与事件、黑名单。

> 浏览器端回归：`/selftest.html`（`app/web/selftest.js`）在隔离临时库上自动遍历 10 个页面并实测 **29 项交互全部通过**（岗位添加/CSV/重评、H1 默认不勾选与勾选确认、主渠道禁止 script 提交、人工提交/HR 回复流转、截止日添加/CSV/review/删除、优化项添加与结论、同步 dry-run、风控事件与 72h 停投、黑名单增删、profile 配置加载/保存、BOSS/猎聘平台配置保存与上限校验、PDF 简历与图片简历上传、平台配置进入 get_jobs 同步载荷、城市与关键词进入 dry-run 载荷）。

> v0.1.5 设置页新增 **平台账号与简历配置**（BOSS直聘 / 猎聘）：启用开关、每日上限（只能 ≤ PRD 默认 10/20）、搜索关键词、目标城市、账号备注（非密；禁止写密码/Cookie）、允许重复沟通（默认关）、BOSS `sendImgResume` 图片简历开关；支持在浏览器选择 PDF/DOCX/DOC/TXT 简历（≤10 MiB）与 JPG/PNG 图片简历上传到本机，照片统一保存为 `upstream/get_jobs/src/main/resources/resume.jpg`；平台开关/上限同步参与风控闸门，关键词与 `sendImgResume`/`allowRepeatChat` 会进入 `gen_getjobs` 载荷。平台账号登录仍需 get_jobs 就绪后扫码，本设置页不保存密码与 Cookie。

> v0.1.6 `gen_getjobs` 补齐：BOSS `cityCode` 取平台配置城市的第一个（get_jobs 原生城市单选，多城需在 get_jobs 面板切换）；猎聘 `keywords`/`city`（首个城市）随 dry-run 载荷输出，写入时 PUT `/api/liepin/config` 并回读校验。设置页修正提示：当前桌面 EXE 只一键启动 Job_finder，get_jobs 需在准备好 `db/getjobs.db` 后手动启动。

| PRD 条目 | 落地 | 说明 |
|---|---|---|
| M0 单一事实源 | `config/profile.template.json` + `data/profile.json` + `/api/profile` | 字段树与敏感分级 S1/S2/S3 按 §6.1；模板保留 PRD 字段拼写（intention/greeting 等） |
| M1 岗位采集/入池 | `jobs.add_job` / `POST /api/jobs` / `import_csv` / UI 添加与 CSV | 强制六字段 100%；缺任一字段拒绝入池；只收 BOSS+猎聘之外的官网/校招/招招/手动也可录；不自动抓取平台账号 |
| M2 去重 | `normalize.make_dedup_key`（公司+岗位名+城市 归一化：去括号/后缀/全半角/大小写）+ `jd_hash` | 同 dedup_key 或同 JD 指纹 → `duplicate=true` 只保留 1 条；`job_seen` 记录 decision |
| M2 黑名单 | `blacklist` 表 + `scoring.blaklist_hit` + UI/API | company / keyword / recruiter / job 四粒度，命中率 100% 拦截（入库即标黑名单） |
| M2 硬过滤 | `scoring.evaluate` | 学历不符（本科/硕士/博士/大专等）、岗位薪资上限 < 期望下限 → 直接丢弃 |
| M2 匹配打分 | `scoring.py` + `config/scoping_weights.json` | 8 维：技能/经历/学历/地点/薪资/时间/方向/公司类型；**首版等权 1/8**；`score=round(100×Σ(w·s)/Σw)`；每条 ≥70 有可读 `match_reason` + 每维明细；`≥70` 进 H1 待确认，`<70` 丢弃 |
| H1–H4 人工检查点 | H1 页（默认全部不勾选，未勾选即不投）/ 台账流转 / H3 填表记录 / M6 周复盘 | H1 确认仅流转到 confirmed，不自动提交；主渠道提交强制 `submitted_by=human` |
| M3a 网申填表 | 台账主渠道（form-pilot）+ H3 填表记录（G1/G2） | **只填不提交**：API 拒绝主渠道 `submitted_by=script`；不驱动表单提交；生成 `out/resume_base.html` 供打印/导入 |
| M3b 平台限速 | `risk.py`（闸门）+ `gen_getjobs.py`（REST 适配）+ `/api/events` | 仅 BOSS/猎聘；日上限 BOSS 10 / 猎聘 20；间隔 60–180s 随机；单次 ≤30min；仅 09:00–21:00；命中风控 ≥72h 全停；事件详情自动脱敏 Cookie/token/密码；`allowRepeatChat=0`、`enabledAi=0` 默认保守 |
| M4 截止日历 | `deadlines` 辅助表 + `/api/dedlines` + CSV 导入 + 每周 review | 手动/招招 CSV 导出粘贴；过期提示；review 标记；不调用招招自动能力 |
| M5 投递台账 | `applications` 表 + `applications.py` + UI | 状态机照 PRD：new→matched→confirmed→submitted→replied→interview→offer / rejected / withdrewn / expired；进行中必须 next_action+next_action_due；`UNIQUE INDEX ux_applications_job_channel` + 跨渠道同 dedup_key 业务拦截，双保险保 G5=0%；HR 回复人工记录 |
| M6 优化台账 | `optimizations` 表 + UI | 现象（要求带数据）/假设/改动/落点/生效日/结果/结论（保留·回滚·继续观察）；G9 闭环率自动算；结论未验证前不计收益 |
| §6 三个生成器 | `syncjobs.py` + `scripts/gen_*.py` + `/api/sync/run` | 全部写前时间戳备份（`backups/`）+ `sync_log` 记录 profile 内容哈希；`gen_formpilot` 生成 `formpilot-backup` v1 信封（含 S3 仅本地→form-pilot）；`gen_resume` 生成 HTML（打印 PDF）并登记 `resumes`；`gen_getjobs` 默认 dry-run，`--write` 时调本地 REST 127.0.0.1:9527：GET 现配置→快照→POST `/api/ai/config`（introduce+保留原 prompt）→PUT `/api/boss/config`（sayHi/期望薪资/enabledAi=0/allowRepeatChat=0）→POST 黑名单→回读校验→写 `sync_log`；**mock 不可达时失败留痕、不写坏库** |
| 敏感红线 | `_sensitives` + `build_getjobs_payload` + `.gitignore` | S2/S3 绝不进入 get_jobs payload（测试断言 phone/email/wechat/hukou/idcard/紧急联系人电话均不出现）；get_jobs 只含 intro/greeting/期望薪资/黑名单；事件详情脱敏；`/api/profile` 不返原值 |
| 风控红线 G6 | `risk.py` | `limit_hit / captcha / ban_suspected` 任一 → paused 至事件+72h，全渠道闸门拒绝；不提供换 IP/代理/改 UA 能力；事件不删除 |
| 指标 G1–G9 | `metrics.py` + 总览卡片 | G1 工时/G2 一次填对率来自 `fill_logs`（H3 记录）；G4 回复率；G5 重复率；G6 事件数；G7 台账覆盖；G8 同步一致性；G9 闭环率；G3 标注来自 get_jobs 运行日志（未接入时显示 —） |
| 硬约束「不改两端源码」 | 本仓库不写 upstream/ 下任何文件 | `upstream/get_jobs` 仅作参考；`gen_getjobs` 只经 REST 写配置数据；`gen_formpilot` 只生成备份 JSON 由用户导入 |

### 本地 REST / API 一览

`GET /api/health | metrics | profile | jobs | apps | blacklist | opts | dedlines | events | fills | sync`
`POST /api/jobs`、`/api/jobs/import-csv`、`/api/jobs/score-all`、`/api/apps/{id}/transition`、`/api/apps/{id}/update`、`/api/apps/create`、`/api/opts`、`/api/opts/{id}`、`/api/blacklist`、`/api/blacklist/remove`、`/api/events`、`/api/fills`、`/api/dedlines`、`/api/dedlines/import-csv`、`/api/dedlines/review`、`/api/dedlines/remove`、`/api/sync/run`、`/api/demo/seed`。

所有写接口返回 `{"ok":true,"data":…}`；规则拒绝为 HTTP 422/409/400 且 `{"ok":false,"error":"中文原因"}`。

---

## 4. 初代边界与后续

1. **get_jobs 真机写入**：已完成 REST 适配与回读校验（端口按 PRD 默认 9527；`JOB_GETJOBS_URL` 可覆盖）；本机当前未启动 get_jobs 服务、也未下载其 `getjobs.db.template`（需从 GitHub Release 获取，当前网络不可达），因此「写入 get_jobs」需你在本机先初始化并启动 get_jobs 后用 `--write` 实测。失败会写 `sync_log=失败` 并不改配置。
2. **form-pilot 备份内部形状**：PRD 只给出 `formpilot-backup` v1 顶层信封与校验项；`formEntries` 初代以 `{label,value,group,key,level}` 字段数组表达（26 个字段），导入前请在 form-pilot 的 Backup 导入页验证；当前网络无法取到 form-pilot 源码（GitHub 不可达，gitee 无镜像），因此未针对其内部 `formEntries` 结构做硬编码。`resumes[]` 保留已有备份内容。
3. **简历导出**：初代 `gen_resume.py` 生成可打印 PDF 的 `out/resume_base.html` 并在 `resumes` 登记；自动导出 PDF/DOCX/JPG 需本机 Office/PDF 工具链，留待下一版（PRD 事实源已就绪）。
4. **招招 / jobs_autoDeliver / sushi**：不属于本次已下载项（GitHub 当前不可达，gitee 也仅镜像 get_jobs）；产品中 M4 用手动/CSV 兜底可用；P4 `jobs_autoDeliver` 未接入（PRD 本就标为实验、不投主账号）。
5. **UI 前端**：`app/web` 单页原生 JS，无外部 CDN；Node.js `node --check app.js` 语法通过；后端 API 全部路由已用 curl 实测 200/正常 JSON。若本机 Chromium 对内建自定义 DOM 方言（本文件按 DSH/Comx 同款写：`querySelector / innerHTML / textContent / dataset / addEventListener`）有差异，可继续以 `GET /api/...` 或命令行使用全部能力，数据不受影响。
6. **Q1–Q7 待用户确认**：按 PRD 默认实现（BOSS 10 / 猎聘 20、8 维等权、包含 S3 只进 form-pilot、无海外 ATS、内推可手动录入）。修改权重直接编辑 `config/scoping_weights.json`；修改后重评 `score-all` 即可。

所有个人信息与生成物仅存在于本机 `Job_finder/data`、`out`、`backups`，已加入 `.gitignore`。
