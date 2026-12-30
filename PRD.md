# 求职投递自动化 · 产品需求文档（PRD v0.2）

| 项目 | 内容 |
|---|---|
| 版本 | v0.2 |
| 日期 | 2026-12-29 |
| 状态 | 评审稿 · Q1–Q7 待确认 |
| 源文件 | `Job_finder/PRD.md` |
| 可视化 | `Job_finder/index.html`（单文件、离线、无 JS） |
| 读者 | 执行者本人 + 后续协作者 |

> 本图为 PRD v0.2 的可视化整理，细节以源文件为准。

---

## §0 一句话说明

**主渠道是网申（form-pilot 填表 + 人工提交），平台批量投递只是补充（get_jobs 限速跑 BOSS / 猎聘）；`profile.json` 是个人信息的单一事实源，向两端分发；不追求全自动——全自动在合规和效果上都是负收益。**

---

## §1 背景与问题

个人求职者需要投递两类岗位：

1. **网申 / ATS**（企业官网、Moka、北森、飞书招聘、Workday、Greenhouse、校招官网）：每家一套表单，字段大量重复（户籍、档案、紧急联系人、CET、家庭信息），单份 15–40 分钟且易填错。**这是主要矛盾。**
2. **招聘平台**（BOSS 直聘、猎聘）：逐个搜、逐个点、逐个改招呼语，每天 1–2 小时机械劳动。**这是次要矛盾。**

### 1.1 五条痛点

| # | 痛点 | 具体表现 |
|---|---|---|
| P-1 | 网申表单重复、耗时长、易错 | 同义字段在不同 ATS 重复出现，单份 15–40 分钟；户籍、档案、声明类字段一填错就要返工 |
| P-2 | 平台投递机械劳动 | 每天 1–2 小时用于搜索、点击、改招呼语 |
| P-3 | 同岗多平台重复投递 | 同一公司在官网、BOSS、猎聘重复出现，缺少统一去重 |
| P-4 | 无台账导致漏跟进 | 错过 HR 消息、面试邀约和截止日期 |
| P-5 | 个人信息散落多处 | 改一处要改四五处，无法保证两端一致 |

### 1.2 为什么网申为主

- 目标岗位质量与转化率更高：企业官网、校招官网和 ATS 是岗位的第一发布入口，也是内推、校招和正式批的主入口。
- get_jobs 的覆盖面本身不足以做主渠道：官方 `docs/guide/config.md` 明确“当前维护 Boss 和猎聘，51job、智联、拉勾已停止维护”，平台渠道只有 **BOSS + 猎聘**；拿它当主渠道会漏掉大量高质量网申机会。
- 因此：**网申是主渠道，平台批量投递只是补充；get_jobs 同时兼作岗位分析数据源。**

### 1.3 已有可复用工具（不虚构其他工具）

| 工具 | 许可 | 形态 | 本项目的用法 |
|---|---|---|---|
| `rockbenben/form-pilot` | MIT | Chrome 扩展，数据本地 | 网申**填表**主力 |
| `loks666/get_jobs` | PolyForm Noncommercial | Java 21 + Spring Boot + Patchright + Next.js GUI + SQLite | 平台批量投递 + 岗位数据源 |
| `ZhiYuanLeo/zhaozhao 招招` | MIT | Tauri2 桌面端 | **只用网申截止表**（133 家招聘源）+ CSV 导出；投递 / 验证码 / 云同步能力一律停用 |
| `INGLSH/jobs_autoDeliver` | MIT | 扩展 + Rust exe | 实习僧 / 牛客；**实验性质，不投主账号** |
| `getsushi/sushi` | MIT | Python | 海外 ATS 备用 |

### 1.4 已核实的关键事实

- get_jobs 官方 `docs/guide/config.md` 明确：“当前维护 Boss 和猎聘，51job、智联、拉勾已停止维护”。**平台渠道只有 BOSS + 猎聘。**
- get_jobs 存储 `boss_data.deliveryStatus` 只有 4 个值（未投递 / 已投递 / 已过滤 / 投递失败），**没有备注、没有 HR 回复状态、没有匹配分、没有 next_action** → 优化记录必须放外部。
- form-pilot 的猎聘 `city` 字段是 antd Select，**无 label，任何 pattern 与 adapter 都匹配不到 → 必须人工填**；猎聘“当前薪资 / 目前状态 / 微信号”画像中无对应字段 → 需手工补。

---

## §2 目标与非目标

### 2.1 目标（G1–G9）

| 目标 | 指标 | 目标值 | 说明 |
|---|---|---|---|
| **G1（主目标）** | 网申单份人工工时 | **≤ 5 分钟** | 现状 15–40 分钟；从打开网申页到人工点击提交的主动操作时间（不含测评、笔试） |
| G2 | 字段一次填对率（H3 纠错前） | **≥ 95%** | H3 未修改的自动填充字段数 ÷ 自动填充字段总数 |
| G3 | 平台单次有效投递人工工时 | **≤ 20 秒（含确认）** | （H1 勾选 + H2 招呼语 + 启动/监控 + 异常处置）÷ 有效投递数 |
| G4 | HR 回复率 | **不低于纯手动基线** | `replied ÷ submitted`，按同一岗位方向对比 |
| G5 | 重复投递率 | **0%** | 同一岗位跨渠道、跨平台重复投递数 ÷ 已投递数 |
| G6 | 封号 / 限流事件 | **0 次（硬红线）** | `events` 中 `limit_hit` / `captcha` / `ban_suspected` 均计为风控事件 |
| G7 | 投递台账覆盖率 | **100%** | 所有已提交投递均能在 `applications` 中追溯 |
| G8 | 改一处后两端一致所需操作 | **≤ 2 分钟** | 改 `profile.json` + 跑一次同步（三个生成脚本按序执行 + 导入/验证） |
| G9 | 优化项闭环率 | **≥ 80%** | 已填写结论的 `optimizations` ÷ 已记录 `optimizations` |

> G1 是主目标；G6 是硬红线。任何优化不得以放宽 G6 或降低 G2 为代价。

### 2.2 非目标与硬约束（不得被“优化”掉）

- ❌ 不把平台批量投递当主渠道；**网申是主渠道**，平台批量投递只是补充，get_jobs 兼作岗位分析数据源。
- ❌ 不追求全自动：**网申只填不提交**，提交必须人工点；**HR 消息人工回复**。
- ❌ **不修改 get_jobs / form-pilot 源码**，只做“生成 + 导入”。理由：get_jobs 为 PolyForm 非商用许可；form-pilot 是 WXT 扩展，改了无法从 Chrome 商店自动更新。
- ❌ 不使用 `ghost-job`（闭源、仓库无源码、需读简历与登录态）及其自动回复 HR 能力。
- ❌ 不做：批量注册 / 多账号养号 / 代理 IP 轮换、破解验证码、简历伪造或事实改写（只允许同一事实的不同表达）、采集或外发他人简历、任何本地数据外发。
- ❌ **风控红线**：疑似封号 / 限流 → 全渠道停投 ≥ 72 小时；不换 IP、不用代理、不改 UA、不用指纹浏览器去“绕过”；不注册小号顶替被封账号。
- ❌ **隐私红线**：只用源码可审计、数据存本地的工具；闭源二进制 / 0★ 新仓不喂主账号 Cookie 和简历；敏感字段（family / 证件号 / 户籍 / 档案）只进 form-pilot，不同步 get_jobs；招招云同步启动后确认处于关闭状态。
- ❌ 平台风控阈值与实现不公开，相关描述必须标注为“基于公开资料与社区反馈的推断”，不得写成对某平台风控的精确描述。

---

## §3 总体流程

### 3.1 流程图（单一事实源 → 双泳道 → 汇合 → 闭环）

```text
                         ┌──────────────────────────────────────────────┐
                         │ M0 个人信息单一事实源                         │
                         │ profile.json / resume_base.pdf/.docx         │
                         │ resume_versions/ / 敏感字段分级               │
                         └──────────────────────┬───────────────────────┘
                                                │ §6 知识库同步（生成 + 导入，不改两端源码）
                  ┌─────────────────────────────┴─────────────────────────────┐
                  │                                                           │
                  ▼ ① form-pilot 备份 JSON / 简历导入                          ▼ ② get_jobs 配置
┌──────────────────────────────────────────────┐      ┌──────────────────────────────────────────────┐
│ P1 主渠道泳道 · 网申 / ATS · form-pilot       │      │ P3 补充渠道泳道 · 平台 · get_jobs             │
│                                              │      │                                              │
│ M1 岗位来源                                  │      │ M1 岗位来源：仅 BOSS + 猎聘                  │
│ 官网 / 校招官网 / 截止表 / Moka / 北森 /      │      │ （智联 / 51job / 拉勾已停止维护）            │
│ 飞书招聘 / Workday / Greenhouse              │      │                                              │
│        ▼                                     │      │        ▼                                     │
│ M2 去重 + 匹配打分 + 黑名单（自研）           │      │ M2 共用打分与黑名单                           │
│        ▼                                     │      │ 优先渠道：内推 > 官网网申 > 猎聘 > BOSS       │
│ M3a form-pilot 填表                          │      │        ▼                                     │
│ Preview and fill / 多值字段 ▾ / 草稿 30 天   │      │ H1 勾选确认（默认不勾选即不投）               │
│        ▼                                     │      │ H2 改招呼语（逐条审阅）                       │
│ H3 逐字段核对 → 人工点提交【最重要】         │      │        ▼                                     │
│ “只填不提交” · 单份 ≤ 5 min                  │      │ M3b get_jobs 限速投递（日上限 / 随机间隔 /    │
│                                              │      │ 单次 ≤ 30 min / 仅工作时段）→ 回写 applications│
└──────────────────────┬───────────────────────┘      └──────────────────────┬───────────────────────┘
                       │                                                     │
                       └──────────────────────┬──────────────────────────────┘
                                              ▼
                         ┌──────────────────────────────────────────────┐
                         │ M5 投递台账 & HR 沟通                         │
                         │ new → matched → confirmed → submitted →       │
                         │ replied → interview → offer / rejected /      │
                         │ withdrawn / expired                           │
                         │ HR 消息人工回复，每日 2 次固定时段，避免“秒回” │
                         └──────────────────────┬───────────────────────┘
                                                │ 每周复盘
                                                ▼
                         ┌──────────────────────────────────────────────┐
                         │ M6 优化台账（external optimizations）        │
                         │ 现象 → 假设 → 改动 → 生效日 → 结果 → 结论     │
                         └───────────────┬──────────────────────────────┘
                                         │ 回流两条路
                      ┌──────────────────┴──────────────────┐
                      ▼                                     ▼
           ① 调整 M2 打分权重与黑名单          ② 调整两端配置：
                                                 profile.json 字段 /
                                                 boss_config 筛选与话术 /
                                                 ai.prompt
```

**关键约束**：get_jobs 没有备注 / 优化记录字段 → 记录放外部 `optimizations`，改动落到两端配置。

### 3.2 流向说明

1. **M0 单一事实源**：`profile.json` + `resume_base.pdf/.docx` + `resume_versions/` + 敏感字段分级。
2. **知识库同步**：经 §6 生成脚本产出可导入物，**不修改两端源码**。
3. **主渠道泳道（P1，网申 / ATS，form-pilot）**：分发①备份 JSON / 简历导入 → M1 岗位来源 → M2 去重、打分、黑名单 → M3a 填表 → **H3 逐字段核对 → 人工点提交**。
4. **补充渠道泳道（P3，平台，get_jobs）**：分发②配置（`ai.introduce` / `boss_config.sayHi` / `boss_blacklist`）→ M1 仅 BOSS + 猎聘 → M2 共用打分与黑名单（优先渠道：内推 > 官网网申 > 猎聘 > BOSS）→ **H1 勾选确认 / H2 改招呼语** → M3b 限速投递。默认不勾选即不投；命中限流立即全停。
5. **汇合**：两个渠道的已提交投递统一写入 M5 `applications`；HR 消息人工回复，每日 2 次固定时段。
6. **每周复盘**：从 M5 与工具日志进入 M6；按“现象 → 假设 → 改动 → 生效日 → 结果 → 结论”闭环。
7. **回流两条路**：① 调整 M2 打分权重与黑名单；② 调整两端配置（`profile.json` 字段 / `boss_config` 筛选与话术 / `ai.prompt`）。

### 3.3 人工检查点 H1–H4

| 检查点 | 触发条件 | 人工动作 | 说明 |
|---|---|---|---|
| **H1** | M2 打分 ≥ 70，进入待确认列表 | 人工勾选确认；**默认不勾选即不投**；核对岗位、公司、渠道、薪资、匹配理由；命中限流立即全停 | 不把“待确认”默认当成“通过” |
| **H2** | 生成了招呼语或要改写招呼语 | 逐条审核 / 改写；只允许同一事实的不同表达；不得伪造经历或夸大 | 不用自动回复 HR |
| **H3（最重要）** | form-pilot 完成填表、尚未提交 | **逐字段核对 → 人工点击提交**；重点核对户籍、档案、声明、紧急联系人、证件号；**只填不提交** | 单份 ≤ 5 min；任何字段不确定就停下来查 `profile.json` |
| **H4** | 每周复盘 | 对比数据、写结论（保留 / 回滚 / 继续观察）；决定是否调整 M2 权重或两端配置 | 下结论前不得把“改动”当“有效” |

---

## §4 工具选型与职责边界

### 4.1 选型结论表

| 环节 | 工具 | 许可 | 形态 | 定位 |
|---|---|---|---|---|
| 网申填表（主） | `form-pilot` | MIT | Chrome 扩展，数据本地 | 网申**填表**主力；只填不提交 |
| 平台批量投递 + 岗位数据源（补充） | `get_jobs` | PolyForm Noncommercial | Java 21 + Spring Boot + Patchright + Next.js GUI + SQLite | 仅 BOSS + 猎聘；限速投递 + 岗位数据源 |
| 网申截止表 | `招招 zhaozhao` | MIT | Tauri2 桌面端 | 只用截止表（133 家）+ CSV 导出；其余能力停用 |
| 实习僧 / 牛客 | `jobs_autoDeliver` | MIT | 扩展 + Rust exe | 实验性质，不投主账号 |
| 海外 ATS 备用 | `sushi` | MIT | Python | 备用通道，不作为主渠道 |
| 去重 / 打分 / 台账 / 优化 / 同步 | 自研模块 | 内部自用 | 本地脚本 + SQLite | M2、M5、M6 与 §6 三脚本；不替代两端工具 |

### 4.2 判据：岗位是否有平台侧统一入口

| 对比维度 | 网申 / ATS（P1/P2） | 招聘平台（P3） |
|---|---|---|
| **核心判据** | **没有平台侧统一入口**：每家企业各自入口 | **有平台侧统一入口**：平台内统一检索与沟通 |
| 岗位入口 | 企业官网、校招官网、Moka、北森、飞书招聘、Workday、Greenhouse | **BOSS 直聘、猎聘**（本次仅这两家） |
| 表单结构 | 每家一套表单；字段大量重复、命名与控件不同 | 平台统一页面；脚本适配一套可复用 |
| 登录方式 | 逐家注册 / 登录，站点各异（执行前逐站确认） | 平台账号；get_jobs 扫码登录，**猎聘仅微信扫码且账号需绑定微信** |
| 自动化可行性 | 填表可以自动化；**提交必须人工**（form-pilot 只填不提交） | 可批量，但直接处于平台风控面，只能**限速 + 人工确认** |
| 人工投入 | **约 5 min / 份** | **约 20 s / 次（含确认）** |
| 典型场景 | 腾讯 / 字节 / 银行 / 国企 / 外企官网、校招网申、Workday、Greenhouse | **BOSS 直聘、猎聘** |
| 渠道定位 | **主渠道** | **补充 / 兜底，限速模式** |

### 4.3 平台 → 渠道映射表（执行时照此走）

| 平台 / 入口 | 渠道优先级与定位 | 工具 | 执行方式 |
|---|---|---|---|
| 企业官网网申 | **P1 主** | form-pilot | 填表 → H3 逐字段核对 → 人工提交 |
| 校招官网 | **P1 主** | form-pilot | 填表 → H3 逐字段核对 → 人工提交 |
| 内推 / 邮件 / 微信群 / 公众号 | **P1 主（纯人工）** | 纯人工 | 不接自动化；只录入台账 |
| 海外 ATS（Workday、Greenhouse 等） | **P2 主** | `sushi` 备用 | 备用通道；按站点逐个确认 |
| 猎聘 | **P3 补充** | get_jobs | 限速；仅微信扫码，账号需绑定微信 |
| BOSS 直聘 | **P3 补充（兜底，限速模式）** | get_jobs | 日上限 10；保守方案为全程手动 |
| 实习僧 / 牛客 | **P4 实验** | jobs_autoDeliver | 不投主账号；不作为常规渠道 |
| 智联招聘 | ~~已停止维护~~ | — | ~~不投入~~ |
| 前程无忧（51job） | ~~已停止维护~~ | — | ~~不投入~~ |
| 拉勾 | ~~已停止维护~~ | — | ~~不投入~~ |

**依据出处**：get_jobs 官方 `docs/guide/config.md` 明确“当前维护 Boss 和猎聘，51job、智联、拉勾已停止维护”；招招仅取截止表 + CSV 导出。**因此平台渠道只有 BOSS + 猎聘。**

### 4.4 不采用清单及理由

| 不采用项 | 理由 | 本项目替代做法 |
|---|---|---|
| `ghost-job` | 闭源、仓库无源码；需读取简历与 BOSS 登录态 | 不安装、不接入；网申只用 form-pilot，平台只用 get_jobs |
| ghost-job 自动回复 HR | 闭源；答错可能被 HR 标记或拉黑 | HR 消息人工回复，每日 2 次固定时段 |
| 招招的自动投递控制台 / 短信验证码 APK / 语音助手 / 云同步 | ★0、2026-12-15 建仓、v1.0.1，含完整云同步服务端与 APK 推送链路 | 只用截止表 + CSV 导出；启动后确认云同步关闭 |
| jobs_autoDeliver 自动投递 | ★2、2026-12-12 建仓；实验性质 | 不投主账号；仅作 P4 实验 |
| 修改 get_jobs / form-pilot 源码 | get_jobs 为 PolyForm 非商用协议，上游更新冲突；form-pilot 是 WXT 扩展，改了无法从 Chrome 商店自动更新 | 只做“生成 + 导入”；配置写库前先备份 |

---

## §5 模块需求 M0–M6

### M0 个人信息单一事实源（基础设施，最先做）

- **目的**：让所有渠道只认一份事实，消灭“改一处要改四五处”。
- **做什么**：
  - `profile.json`：全部个人信息的唯一权威文件。
  - `resume_base.pdf` + `resume_base.docx`：1–2 页 A4，文本可选中，**非扫描件**。
  - `resume_versions/`：按方向保存版本；只允许改表述与排序，**不得改事实**，并记录 `diff_vs_base`。
  - 字段分组：基本信息 / 联系方式与地址 / 户籍与档案 / 应届与学历 / 紧急联系人 / 家庭与声明 / 求职意向 / 业务专长 / 教育背景 / 工作经历。
  - 敏感分级：`family`、证件号、户籍、档案为高敏，只进 form-pilot，不同步 get_jobs。
- **已知边界**：`profile.json` 是事实源，不是模板生成器；任何“优化表达”都不能改变事实、时间、学历、薪资期望。
- **验收**：任取 3 家不同 ATS 网申，form-pilot 一次填完，人工纠错 ≤ 5 个字段。

### M1 岗位采集

- **目的**：把主渠道与补充渠道的岗位收进一个可评分、可追溯的池子。
- **做什么**：
  - 主渠道：招招 133 家截止表 / 手动 CSV + 官网直连 + 内推录入。
  - 补充渠道：get_jobs 站内搜索 BOSS / 猎聘。
  - 统一写入 `jobs` 表；每条必须有 `jd_text`（打分用）与 `job_url`。
- **已知边界**：平台岗位范围仅 BOSS + 猎聘；智联 / 51job / 拉勾已停止维护，不采集、不投入。
- **验收**：入池岗位 100% 具备 `source_platform`、`company`、`title`、`city`、`job_url`、`jd_text`；无 `jd_text` 的岗位不得进入 M2。

### M2 去重与匹配打分（自研，不依赖任何脚本）

- **目的**：决定“投什么”。这是唯一直接决定投递质量的环节；脚本只负责“投”，不负责“投什么”。
- **做什么**：
  - 去重：`job_seen` 使用 `company + title + city` 归一化键 + `jd_hash`；**跨平台同岗算重复，同公司同岗只投一次**。
  - 黑名单：公司 / 关键词 / 招聘者 / 岗位来自 `blacklist` 表；薪资下限、学历不符按 `profile.json` 与岗位要求做硬过滤。
  - 打分：技能 · 经历 · 学历 · 地点 · 薪资 · 时间 · 方向 · 公司类型，8 维加权，输出 **0–100** 分 + 可读理由：
    `score = round(100 × Σ(wᵢ × sᵢ) / Σwᵢ)`，`sᵢ ∈ [0,1]`。
    **首版 8 维等权（各 1/8）**；后续按 M6 的回复率 / 面试转化调整并留痕。等权是产品初始值，不是平台事实。
  - 分流：**≥ 70 进 H1 待确认列表，< 70 丢弃**。
  - 理由示例：“匹配 82：React 组件库经验命中；缺自动化测试经验，需确认占比”。
- **已知边界**：分数只做辅助决策，不替代 H1 人工确认；无 JD 的岗位无法可靠评分，不入池。
- **验收**：同一公司同岗跨平台只保留 1 条可投递记录；黑名单命中率 100% 拦截；每条 ≥ 70 分岗位都有 `match_reason`；重复投递率 = 0%。

### M3a 主渠道：form-pilot 网申填表

- **目的**：把网申单份人工工时从 15–40 分钟降到 ≤ 5 分钟，同时保持人工最终把关。
- **做什么**：
  - 前置：安装 form-pilot 扩展；`profile.json` 已同步；简历 PDF 可导入。
  - 流程：打开网申页 → **Preview and fill** → 选择字段 → **H3 逐字段核对** → **人工点击提交**。
  - 多值字段：用 **▾** 按站点切换可选值。
  - 草稿：保留 **30 天 / URL**；重开先 **Restore draft**。
- **已知边界**：
  - 猎聘 `city` 字段是 antd Select，无 label，pattern / adapter 都匹配不到 → **必须人工填**。
  - 猎聘“当前薪资 / 目前状态 / 微信号”在画像中无对应字段 → 手工补。
  - “只填不提交”是硬规则；form-pilot 不负责提交，不绕过平台校验。
- **验收**：单份 ≤ 5 分钟；字段一次填对率 ≥ 95%；H3 前无自动提交行为；连续 2 周零错投（P1 出口）。

### M3b 补充渠道：get_jobs 限速投递（仅 BOSS + 猎聘）

- **目的**：在可控风控暴露下补充平台机会，并把岗位画像数据带回 M6。
- **前置**：JDK 21 + Gradle；扫码登录（**猎聘仅微信扫码且账号需绑定微信**）；`ai.introduce` 已同步。
- **流程**：M2 待投列表 → 导入 → **H1 勾选确认**（默认不勾选即不投）→ **H2 生成 / 改招呼语** → 限速执行 → 回写 `applications`。
- **必须启用的运行约束**：
  - 日上限：BOSS **10**（兜底模式）/ 猎聘 **20**；
  - 随机间隔 **60–180 秒**；单次运行 **≤ 30 分钟**；仅 **09:00–21:00**；
  - `boss_config.waitTime` 保持默认不调低；`allowRepeatChat` 默认关闭；
  - 命中限流 / 频繁验证码 → **立即全停，不重试、不换 IP、不改参数重跑**。
- **已知边界**：平台风控阈值不公开；相关描述均为基于公开资料与社区反馈的推断；任何参数只能降强度，不能用来绕过平台管控。
- **验收**：单次有效投递人工工时 ≤ 20 秒（含确认）；每次有效投递都有 `applications` 记录；P3 试运行连续 7 天零风控事件；回复率不低于纯手动基线。

#### M3b 可用配置表

| 配置项 | 作用 / 取值要求 | 执行约束 |
|---|---|---|
| `boss_config.keywords` / `cityCode` / `industry` / `jobType` / `experience` / `degree` / `salary` / `scale` / `stage` | 搜索与筛选条件 | 只按 `profile.json` 与目标岗位设定；不擅自扩大范围 |
| `boss_config.expectedSalaryMin` / `expectedSalaryMax` | 期望薪资范围 | 与 `profile.intention.expected_salary` 一致；不虚报 |
| `boss_config.sayHi` | **AI 返回为空时的兜底招呼语** | **不预留会中断投递**；与 `profile.greeting` 同步；H2 审核 |
| `boss_config.enableAi` | AI 生成招呼语开关 | 开启后仍需 H2 人工审核，禁止直接群发 |
| `boss_config.sendImgResume` | 发送简历图片 | 只用 M0 生成的版本；生成前核对事实 |
| `boss_config.allowRepeatChat` / `repeatChatMessages` | 与已沟通 HR 再次打招呼 | **默认关闭**；避免骚扰已沟通 HR |
| `boss_config.filterDeadHr` / `deadStatus` | 过滤不活跃 HR | 减少无效投递；阈值按工具默认 |
| `boss_config.waitTime` / `debugger` | 降速 / 调试参数 | **不要调低**；不用于绕过平台检测 |
| `boss_blacklist` | `company` / `recruiter` / `job` 三粒度黑名单 | 带原因；支持自学习（HR 回“不合适 / 已招满”自动拉黑）；人工复核 |
| `ai.introduce` | AI 使用的个人介绍 | 从 `profile.json` 的 `intro` 生成并同步；只写事实 |
| `ai.prompt` | 招呼语生成提示 | 与 `profile.json` 同步核对；改动走 M6，不得添加不实事实 |
| `config` KV | 其他运行配置键值 | 每次变更记入 `optimizations`；写前备份 |

#### 数据源价值（boss_data）

`boss_data` 含 `companyName` / `jobName` / `salary` / `hrName` / `hrActiveStatus` / `deliveryStatus` / `jobDescription` / `jobUrl` / `industry` / `financingStage` / `companyScale` → 供 M6 做回复率与岗位画像分析。**注意**：`deliveryStatus` 只有 4 个值，没有 HR 回复状态；回复数据以外部 `applications.hr_replied_at` 为准，按公司 / 岗位 / 行业等维度关联分析。

### M4 网申截止日历

- **目的**：不再错过网申截止日期，优先保证主渠道的时效性。
- **做什么**：
  - 使用招招截止表（**133 家招聘源**）的**截止表 + CSV 导出**。
  - 停用自动投递控制台 / 短信验证码 APK / 语音助手 / 云同步。
  - 启动后**确认云同步处于关闭状态**。
  - 兜底：手动 CSV 日历（公司 / 岗位 / 截止日 / 状态 / 链接），每周一 review。
- **已知边界**：招招在本项目里只是数据源，不承担投递；自动投递 / 验证码 / 云同步一律停用。
- **验收**：招招云同步确认关闭；已采集且给出截止日的岗位 100% 入历；每周一完成一次 review；无截止日遗漏。

### M5 投递台账与 HR 沟通

- **目的**：统一记录所有投递与后续动作，防止漏跟进，并为 M2 提供反馈数据。
- **做什么**：
  - `applications` 状态机：`new → matched → confirmed → submitted → replied → interview → offer / rejected / withdrawn / expired`。
  - HR 消息**人工回复**，每日 **2 次固定时段**，避免“秒回”特征。
  - 面试 / Offer 独立记录；用于反推哪类岗位回复率高 → 迭代 M2 权重。
  - 记录 `channel`、`tool`、`resume_version`、`greeting_text`、`submitted_by`、`next_action` 与到期日。
- **已知边界**：get_jobs 的 `boss_data.deliveryStatus` 没有备注、HR 回复状态、匹配分、`next_action`，所以这些信息全部放外部 `applications`，不能依赖 get_jobs 代管。
- **验收**：已投递岗位台账覆盖率 100%；处于进行中的记录必须填写 `next_action` 与 `next_action_due`；HR 回复 100% 人工；面试 / Offer 有独立记录。

### M6 优化台账（新增）

- **目的**：把“感觉没效果”变成可复盘的实验；解决 get_jobs 无备注 / 优化记录字段的问题。
- **为什么需要**：get_jobs 没有备注、HR 回复状态、匹配分、`next_action` 等字段；优化记录必须放外部，否则改了什么、何时生效、结果如何都不可追溯。
- **`optimizations` 表字段**：`id` / `phenomenon`（带数据，如“猎聘投递 40 个，回复 1 个”）/ `hypothesis` / `change_desc`（改了什么、落在哪：`profile.json` 字段、`boss_config.xxx`、`boss_blacklist`、`ai.prompt`、M2 权重、网申流程）/ `change_target` / `effective_date` / `result` / `conclusion`（**保留 · 回滚 · 继续观察**）/ `created_at`。
- **数据来源（5 类）**：
  1. get_jobs `boss_data` + 分析页；
  2. 外部 `applications` 表；
  3. form-pilot 的 `mapping-journal` / `fill-feedback` / `mapping-history`；
  4. form-pilot `docs/job-board-fields.md` 已知缺口；
  5. H3 纠错记录。
- **闭环流程（每周一次）**：观察指标 → 写现象与假设 → 改配置（不改源码）→ 记生效日 → 下周对比结果 → 写结论 → 回流调整 M2 权重。
- **已知边界**：每次尽量只改一个变量；结论未验证前不把改动写成收益；任何改动不得触碰 get_jobs / form-pilot 源码。
- **验收**：优化项闭环率 ≥ 80%（G9）；每条优化记录都有 `change_target` 与结论；有效改动全部落在两端配置或 M2 规则。

#### M6 数据来源表（5 类）

| 数据源 | 提供什么 | 在 M6 中的用途 |
|---|---|---|
| get_jobs `boss_data` + 分析页 | 公司 / 岗位 / 薪资 / HR 活跃状态 / 行业 / 融资阶段 / 规模 / 投递状态 | 岗位画像与回复率分组；HR 回复状态以外部 `applications` 为准 |
| `applications` 表 | submitted / hr_replied_at / interview / offer / next_action | 回复率、面试转化、闭环结果的主数据 |
| form-pilot `mapping-journal` / `fill-feedback` / `mapping-history` | 填表反馈、字段映射历史 | 定位 H3 高频纠错与字段缺口 |
| form-pilot `docs/job-board-fields.md` | 已知字段缺口 | 判断是工具限制还是 `profile.json` 缺字段 |
| H3 纠错记录 | 人工核对时改过哪些字段 | 修正 `profile.json` / mapping，计入 G2 |

---

## §6 知识库同步（新增）

### 6.1 `profile.json` 字段树与敏感字段分级

```json
{
  "basic": { "name": "…", "gender": "…", "birthday": "…", "political_status": "…",
             "phone": "…", "email": "…", "wechat": "…", "current_city": "…" },
  "address": { "mailing_address": "…", "postal_code": "…",
               "hukou": "…", "archive_location": "…" },
  "education": [{ "school": "…", "degree": "…", "major": "…", "start": "YYYY-MM", "end": "YYYY-MM" }],
  "experience": [{ "company": "…", "title": "…", "start": "YYYY-MM", "end": "YYYY-MM", "summary": "…" }],
  "projects": [{ "name": "…", "role": "…", "start": "YYYY-MM", "end": "YYYY-MM", "summary": "…" }],
  "skills": [{ "name": "…", "level": "…" }],
  "intention": { "role": "…", "expected_salary": "…", "available_from": "…", "locations": ["…"] },
  "family": { "emergency_contact": { "name": "…", "relation": "…", "phone": "…" },
              "members": [{ "relation": "…", "name": "…" }],
              "declaration_preference": "…" },
  "idcard": { "number": "…" },
  "intro": "…",
  "greeting": "…"
}
```

| 分级 | 字段 | 允许流向 |
|---|---|---|
| **S3 高敏** | `family`、`idcard.number`、`address.hukou`、`address.archive_location` | **只进 form-pilot**；不同步 get_jobs |
| **S2 联系信息** | `basic.phone` / `email` / `wechat`、`address.mailing_address` / `postal_code` | 仅本地可审计工具与本人简历使用；脚本不写入 get_jobs 配置 / 话术字段 |
| **S1 可分发** | 公开背景、教育、经历、项目、技能、求职意向、`intro`、`greeting` | 可生成两端配置与简历版本 |

- `intro` → get_jobs `ai.introduce`
- `greeting` → get_jobs `boss_config.sayHi`
- 原则：同一事实可以换表达；不得改事实（时间、学历、薪资、经历、身份）。

### 6.2 三个生成脚本

| 脚本 | 输入 | 输出 | 目标端接口 |
|---|---|---|---|
| `gen_formpilot.py` | `profile.json` + 现有 form-pilot 备份 | `formpilot-backup.json`（`formpilot-backup` v1） | form-pilot 备份导入（生成后由用户导入） |
| `gen_resume.py` | `profile.json` + 简历底稿 / 模板 | `resume_base.pdf` / `.docx` / `.jpg` | form-pilot 简历导入 + get_jobs `sendImgResume` |
| `gen_getjobs.py` | `profile.json`（含 `intro` / `greeting`） | 写 `./db/getjobs.db` 或 REST `http://127.0.0.1:9527` | get_jobs 配置 / 数据写入点 |

**同步顺序**：改 `profile.json` → 跑三个脚本 → 导入 form-pilot → 启动 get_jobs 验证（配置需重启 / 刷新才生效）。
**安全要求**：写库前自动备份带时间戳副本；同步记录写入 `sync_log`。
**验收（G8）**：改一处 → 两端生效 ≤ 2 分钟；可 diff、可回滚；敏感字段未进入 get_jobs。

### 6.3 form-pilot 备份格式与简历导入限制

**备份格式 `formpilot-backup` v1**（来源：`lib/storage/backup.ts` 的 `exportFullBackup()` / `importBackupJson()`）：

```json
{
  "format": "formpilot-backup",
  "version": 1,
  "exportedAt": "ISO-8601",
  "resumes": [],
  "activeResumeId": "…",
  "settings": {},
  "formEntries": [],
  "fieldDomainPrefs": {},
  "profileDomainPrefs": {}
}
```

- 导入侧校验：`format` / `version` / `resumes[]`（`isResumeBackup`）/ 映射数据（`parseMappingBackup`）。
- **脚本只做生成 + 导入，不写 form-pilot 内部存储。**
- `version` 变更时脚本需同步调整，记入风险 **R9**。

**简历导入限制**（来源：`docs/resume-import.md`）：

| 项目 | 限制 / 行为 |
|---|---|
| PDF | 需可选中文本；≤ 50 页；多列会串行；扫描件需先 OCR |
| DOCX | 读 XML / 表格 / 页眉页脚；注意单元格顺序与重复表头 |
| DOC | 仅部分 Word 97–2003 / HTML 导出 |
| 文件大小 | ≤ 10 MiB |
| 提取文本 | ≤ 250,000 字符 / 12,000 行 |
| DOCX XML 部件 | 合计 ≤ 8 MiB |
| 隐私 | 本地解析；文件与源文本只在内存；只有确认后的字段写入扩展存储 |

### 6.4 get_jobs 写入点

| 数据 | 写入点 / 接口 | 规则 |
|---|---|---|
| `ai.introduce` | SQLite 或 `AiConfigController` | 从 `profile.intro` 生成；只写事实；写后回读校验 |
| `boss_config.sayHi` | `BossConfigController` | 从 `profile.greeting` 生成；**不得为空**（AI 返回为空时兜底） |
| `boss_blacklist` | `type` + `value`（SQLite） | `type` = `company` / `recruiter` / `job`；记录原因 |
| `config` KV | `ConfigController` | 键值配置；写前备份；改动记入 M6 |
| 投递数据（只读） | `JobController` / `BossAnalyticsController` 读取 `boss_data` | 不直接改动；M6 只读分析 |

**连接**：`jdbc:sqlite:./db/getjobs.db`；GUI / REST：`http://127.0.0.1:9527`。

### 6.5 硬约束与敏感文件清单

| 文件 / 位置 | 敏感内容 | 处理要求 |
|---|---|---|
| `profile.json` | 全部个人信息 | 本地保存；加入 `.gitignore`；不外发、不上传 |
| `formpilot-backup.json` | 明文手机号 / 证件号 / 家庭信息 | 本地保存；加入 `.gitignore`；导入完不留在共享目录 |
| `getjobs.db` | 配置 + 投递记录 + **Cookie 登录态** | 本地保存；不拷入仓库；不外发 |
| `resume_base.pdf` / `resume.jpg` | 简历个人信息 | 本地保存；不投给闭源二进制 / 0★ 新仓 |
| 浏览器扩展存储 | form-pilot 保存的表单与简历 | 只留在本机浏览器；不导出到公开位置 |

**统一规则**：全部本地 + `.gitignore` + 不外发 + 不上传；招招启动后确认云同步关闭。

---

## §7 数据模型

> 所有表存本地 SQLite / 本地文件；字段名照此实现；时间统一用 ISO-8601 字符串。

### 7.1 `jobs`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 岗位唯一 ID |
| `source_platform` | TEXT | 来源（官网 / 校招官网 / 招招截止表 / BOSS / 猎聘等） |
| `company` | TEXT | 公司名（归一化前原值同时保留于采集日志） |
| `title` | TEXT | 岗位名 |
| `city` | TEXT | 城市 |
| `salary_range` | TEXT | 薪资范围 |
| `job_url` | TEXT | 岗位链接 |
| `jd_text` | TEXT | JD 全文，M2 打分输入 |
| `jd_hash` | TEXT | JD 指纹 |
| `dedup_key` | TEXT | 归一化去重键 |
| `match_score` | INTEGER | 0–100 |
| `match_reason` | TEXT | 可读匹配理由 |
| `first_seen_at` | TEXT | 首次采集时间 |
| `status` | TEXT | 采集 / 筛选状态 |

### 7.2 `applications`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 投递记录 ID |
| `job_id` | INTEGER FK → `jobs.id` | 岗位 ID |
| `channel` | TEXT | `main` / `supplement` / `experiment` / `manual` |
| `tool` | TEXT | `form-pilot` / `get_jobs` / `manual` |
| `resume_version` | TEXT | 使用的简历版本 |
| `greeting_text` | TEXT | 实际发送的招呼语 |
| `submitted_at` | TEXT | 提交时间 |
| `submitted_by` | TEXT | `script` / `human` |
| `hr_replied_at` | TEXT | HR 回复时间（人工记录，nullable） |
| `status` | TEXT | `new` / `matched` / `confirmed` / `submitted` / `replied` / `interview` / `offer` / `rejected` / `withdrawn` / `expired` |
| `next_action` | TEXT | 下一步动作 |
| `next_action_due` | TEXT | 下一步到期时间 |
| `notes` | TEXT | 备注 |

**唯一索引**：`applications(job_id, channel)` 唯一 → 结构性防同一岗位同一渠道重复投递；跨渠道同岗由 M2 去重键与统一 `job_id` 在投递前拦截，二者叠加保证 G5 = 0%。

```sql
CREATE UNIQUE INDEX ux_applications_job_channel
  ON applications(job_id, channel);
```

### 7.3 `job_seen`

| 字段 | 类型 | 说明 |
|---|---|---|
| `dedup_key` | TEXT | `company + title + city` 归一化键 |
| `company` | TEXT | 公司名 |
| `title` | TEXT | 岗位名 |
| `city` | TEXT | 城市 |
| `jd_hash` | TEXT | JD 指纹 |
| `first_seen_at` | TEXT | 首次见到时间 |
| `decision` | TEXT | `apply` / `skip` / `blacklist` |

### 7.4 `blacklist`

| 字段 | 类型 | 说明 |
|---|---|---|
| `type` | TEXT | `company` / `keyword` / `recruiter` / `job` |
| `value` | TEXT | 命中值 |
| `reason` | TEXT | 拉黑原因 |
| `created_at` | TEXT | 创建时间 |

### 7.5 `resumes`

| 字段 | 类型 | 说明 |
|---|---|---|
| `version` | TEXT PK | 简历版本号 |
| `file_path` | TEXT | 文件路径（仅本地） |
| `direction` | TEXT | 岗位方向 |
| `diff_vs_base` | TEXT | 相对 base 的表述 / 排序差异 |
| `created_at` | TEXT | 创建时间 |

### 7.6 `events`

| 字段 | 类型 | 说明 |
|---|---|---|
| `ts` | TEXT | 事件时间 |
| `type` | TEXT | `limit_hit` / `captcha` / `ban_suspected` / `error` / `pause` |
| `platform` | TEXT | BOSS / 猎聘 / form-pilot 等 |
| `detail` | TEXT | 详情；不得存 Cookie 或完整敏感信息 |

### 7.7 `optimizations`（M6）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 优化项 ID |
| `phenomenon` | TEXT | 现象（必须带数据） |
| `hypothesis` | TEXT | 假设 |
| `change_desc` | TEXT | 改了什么、落在哪 |
| `change_target` | TEXT | `profile.json` 字段 / `boss_config.xxx` / `boss_blacklist` / `ai.prompt` / M2 权重 / 网申流程 |
| `effective_date` | TEXT | 生效日期 |
| `result` | TEXT | 下周对比结果 |
| `conclusion` | TEXT | `保留` / `回滚` / `继续观察` |
| `created_at` | TEXT | 创建时间 |

### 7.8 `sync_log`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 同步记录 ID |
| `ts` | TEXT | 同步时间 |
| `script` | TEXT | 执行的脚本 |
| `profile_version` | TEXT | 本次 profile 版本（内容哈希 / 版本号） |
| `target` | TEXT | form-pilot / get_jobs / resume |
| `status` | TEXT | 成功 / 失败 |
| `backup_path` | TEXT | 写库前时间戳备份路径 |
| `note` | TEXT | 备注 / 失败原因 |

---

## §8 里程碑 P0–P4

| 阶段 | 内容 | 出口标准 |
|---|---|---|
| **P0 基础设施** | M0 单一事实源、M2 去重打分、M5 台账、黑名单 | 3 家 ATS 纠错 ≤ 5 字段；台账覆盖 100% |
| **P1 网申主渠道【核心】** | M3a 标准化、H3 流程、M4 截止日历、M6 启用 | 单份 ≤ 5 分钟；一次填对率 ≥ 95%；连续 2 周零错投 |
| **P2 知识库同步** | §6 三脚本、备份 / 导入、写库前备份、`sync_log` | 改一处两端生效 ≤ 2 分钟；可 diff、可回滚；敏感字段未同步到 get_jobs |
| **P3 平台补充渠道【唯一有风控面的阶段】** | M3b BOSS + 猎聘限速投递（默认 10 / 20） | 连续 7 天零风控事件；回复率不低于手动基线 |
| **P4 优化闭环** | M6 数据闭环、M2 权重迭代 | 闭环率 ≥ 80%；面试转化提升可归因 |

**准入门槛**：上一阶段未达标不推进；**P3 门槛是“零风控事件”**；一旦出现限流 / 封号迹象，**P3 降级为纯手动且不重试绕过**。

---

## §9 风控与合规

### 9.1 红线 5 条（触发即停，不讨论）

1. 疑似封号 / 限流 → **全渠道停投 ≥ 72 小时**。
2. **不换 IP、不用代理、不改 UA、不用指纹浏览器**去“绕过”（属于对抗平台管控，且只解决网络层一档，其余六档照抓）。
3. **不注册小号**顶替被封账号。
4. **不外发** `profile.json` / 备份 JSON / 简历 / Cookie。
5. 主渠道本身不涉及平台风控，**风险全部集中在 P3**。

### 9.2 限速表

> **免责说明**：平台风控阈值与实现不公开。本节所有“平台侧事实”均为**基于公开资料与社区反馈的推断**，不是对任何平台风控的精确描述。

| 参数 | 我方初始值 | 平台侧事实（基于公开资料与社区反馈的推断） |
|---|---|---|
| BOSS 日上限 | **10**（兜底模式） | 平台打招呼限额约 **150 次 / 日**；我们主动取更低值 |
| 猎聘日上限 | **20** | 主动私信有频控，以平台提示为准 |
| 投递间隔 | **60–180 秒随机** | 平台侧会识别固定间隔；禁用固定间隔 |
| 单次运行时长 | **≤ 30 分钟** | 之后强制冷却；不长时间连续运行 |
| 活跃时段 | **09:00–21:00** | 禁深夜投递 |
| `boss_config.waitTime` | 保持默认，**不调低** | 工具内置等待参数 |
| `boss_config.allowRepeatChat` | **关闭** | 避免骚扰已沟通 HR，降低举报概率 |
| 智联 / 51job / 拉勾 | **不启用** | 已停止维护，不投入 |

### 9.3 平台怎么发现自动化（按检测成本从低到高，7 类）

`01 业务层异常` `02 HR 举报标记` `03 行为节律` `04 内容指纹` `05 设备与浏览器特征` `06 网络层` `07 账号关联`

1. **业务层异常**：超日上限 / 同岗重复 / 转化率极低；最常见、最有效。
2. **HR 举报标记**：HR 标记“不合适 / 骚扰 / 垃圾” → 反向降权；**海投的主要死因**。
3. **行为节律**：固定间隔 / 24 小时不间断 / 停留过短 / 无点击轨迹。
4. **内容指纹**：同一简历哈希 / 同一招呼语模板大量复制。
5. **设备与浏览器特征**：CDP 特征、`navigator.webdriver`、缺失插件、TLS 指纹、分辨率固定。
6. **网络层**：数据中心或代理 IP、多账号同 IP、异地登录。
7. **账号关联**：手机号 / 设备指纹 / 身份证；一号被封牵连新号。

> 再次声明：以上为**基于公开资料与社区反馈的推断**；平台阈值与实现不公开，文档不构成对某平台风控的精确描述。

### 9.4 处置阶梯（一般不是一步封死）

| 级别 | 表现 | 应对 |
|---|---|---|
| **① 降权 shadow ban** | 简历不被推荐、打招呼收不到、岗位变少；**用户通常完全无感**，最常见也最危险 | 靠回复率监控发现；停投 **1–2 周** |
| **② 限流** | “今日沟通次数已满”、频繁验证码 | **立即停投 72 小时起** |
| **③ 短期封禁** | 封禁 1–7 天 | 停投并评估是否继续使用脚本 |
| **④ 永久封禁** | 账号停用、简历下架；无法恢复；手机号可能被关联 | 不再使用该账号做自动化；不注册小号顶替 |

### 9.5 法律与协议

- 各平台用户协议普遍禁止自动化访问 / 批量投递 / 爬取，**违约后果是账号处置**。
- 理论上平台可依《反不正当竞争法》主张权利，但对个人求职者提起诉讼的公开案例极少。
- **结论**：风险可控但不等于零；**降低风险的唯一有效手段是降低自动化强度，而不是提高绕过能力**。

### 9.6 隐私

- 敏感个人信息范围：家庭 / 紧急联系人 / 声明、证件号、户籍、档案，以及手机号、邮箱、微信号、通讯地址、Cookie、简历全文。
- 只用**源码可审计、数据存本地**的工具；闭源二进制 / 0★ 新仓**不喂主账号 Cookie 和简历**。
- 招招启动后**确认云同步处于关闭状态**。
- 敏感字段分级执行 §6.1：S3 只进 form-pilot，不同步 get_jobs；所有本地敏感文件加入 `.gitignore`，不外发、不上传。

---

## §10 度量与复盘

| 指标 | 定义 | 频率 | 目标 / 红线 |
|---|---|---|---|
| 网申单份工时 | 从打开网申页到人工提交的主动操作时间 | 每周 | ≤ 5 分钟（G1） |
| 字段一次填对率 | H3 未修改的自动填充字段 ÷ 自动填充字段总数 | 每周 | ≥ 95%（G2） |
| 日投递量（按渠道） | 当日 `submitted` 的 `applications`，按 `channel` 拆分 | 每日 | 预算内；不得突破限速 |
| HR 回复率 | `hr_replied_at` 非空数 ÷ `submitted` 数 | 每周 | 不低于纯手动基线（G4） |
| 面试转化率 | `interview` 数 ÷ `submitted` 数 | 每周 | 跟踪；用于反推 M2 权重 |
| 有效投递率 | `match_score ≥ 70` 且已投递数 ÷ 总采集数 | 每周 | 跟踪 |
| 重复投递率 | 同一岗位跨渠道 / 跨平台重复投递数 ÷ 已投递数 | 每周 | 0%（G5） |
| **风控事件数** | `events` 中 `limit_hit` / `captcha` / `ban_suspected` 事件数 | 每日 | **0，红线（G6）** |
| **优化项闭环率** | 已填写结论的 `optimizations` ÷ 已记录 `optimizations` | 每周 | ≥ 80%（G9） |
| **同步一致性** | `profile.json` 与两端实际生效字段的不一致字段数 | 每次同步后 | 0（G8 支撑） |

**复盘动作**：

1. 每周用 `interview` / `offer` 数据反推 M2 权重。
2. 出现风控事件 → 回退上一里程碑并调低限速。
3. 网申填错字段 → 反向补 `profile.json`，并在 M6 记录。

---

## §11 风险登记册 R1–R10

| ID | 风险 | 概率 | 影响 | 缓解 |
|---|---|---|---|---|
| R1 | 主账号被封 | 中 | 高 | 仅 P3 有风控面；BOSS 10 / 猎聘 20；随机间隔 60–180s；单次 ≤ 30min；仅 09:00–21:00；疑似即全停 ≥ 72h；保留手动投递能力 |
| R2 | 降权无感知 | 高 | 中 | 监控 HR 回复率与有效投递率；异常低于基线即停投 1–2 周；不依赖平台不透明指标 |
| R3 | 平台改版导致脚本失效 | 高 | 中 | 工具固定版本；小批量试跑；失效即退回手动；不自行改源码、不绕过 |
| R4 | 简历 / 个人信息外泄 | 低 | 高 | 只用可审计本地工具；不喂闭源 / 0★ 新仓 Cookie 与简历；敏感字段分级；`.gitignore`；不外发 |
| R5 | 网申填错字段（户籍 / 档案 / 声明） | 中 | 中 | **H3 人工逐字段核对 + 只填不提交**；错题反向补 `profile.json`；连续 2 周零错投才推进 |
| R6 | 0★ 新工具不可靠 | 中 | 中 | 只用招招数据展示 / 截止表 + CSV；停用自动投递、验证码 APK、语音助手、云同步；启动确认关闭 |
| R7 | get_jobs 非商用许可 | — | 低 | 仅自用，不对外分发、不商业化 |
| R8 | get_jobs 单点依赖：只维护 BOSS + 猎聘 | 高 | 中 | P3 仅作为补充；主渠道 M1 不依赖 get_jobs；平台不可用时退回纯手动，不拼凑其他渠道 |
| R9 | 同步脚本与上游格式不同步（备份 version / db schema / API 变更） | 中 | 中 | 固定并记录上游版本；同步前校验 schema / `format` / `version`；先备份再写；失败回滚；`sync_log` 留痕；格式变更即更新脚本 |
| R10 | 明文敏感文件泄露（profile.json / 备份 JSON / getjobs.db / Cookie） | 低 | 高 | 全部本地保存 + `.gitignore` + 最小暴露；不外发、不上传；写前时间戳备份；评审 / 截图前脱敏 |

---

## §12 待确认问题（7 条）

1. **Q1 · 目标公司清单**：前置依赖；决定 M1 优先级、M2 公司类型权重与黑名单初始值。
2. **Q2 · 目标岗位方向与城市**：决定 `boss_config.keywords` / `cityCode`、简历版本方向与 M2 权重。
3. **Q3 · 是否需要海外 ATS 覆盖**：决定是否启用 `sushi` 作为备用通道。
4. **Q4 · BOSS / 猎聘日投递预算**：我方默认 10 / 20；确认是否下调或调整。
5. **Q5 · 是否有内推渠道**：内推优先级高于网申，会改变主渠道结构。
6. **Q6 · `profile.json` 是否包含户籍 / 档案 / 家庭 / 证件号**：默认包含，但**只同步 form-pilot**。
7. **Q7 · 是否接受“BOSS 全程手动”的保守方案**：若接受，则 P3 只做猎聘。

---

## 页脚 · v0.2 变更摘要

1. 修正 get_jobs 平台范围：仅 BOSS + 猎聘，智联 / 51job / 拉勾已停止维护。
2. 渠道优先级重排：网申主渠道，平台仅补充。
3. 新增 M6 优化台账，解决 get_jobs 无优化记录字段的问题。
4. 新增知识库同步（§6），profile.json 单一事实源，生成 + 导入。
5. 里程碑重排为 P0–P4，P3 是唯一有风控面的阶段。
6. 限速表补充平台侧事实，并标注为基于公开资料与社区反馈的推断。
7. 风险新增 R8 / R9 / R10。
8. 章节重编号。

**本图为 PRD v0.2 的可视化整理，细节以源文件为准。**
