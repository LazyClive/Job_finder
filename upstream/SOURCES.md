# 上游客源与下载状态（下载项目均在 Job_finder 下级目录 upstream/）

> 本产品**不修改**任何上游项目源码；`upstream/` 仅作参考与后续本机安装来源。
> 采集时间：2026-12-29 21:5x–22:0x（Asia/Shanghai）。

| 上游客源 | PRD 角色 | 官方地址 | 本机下载状态 | 说明 |
|---|---|---|---|---|
| `loks666/get_jobs` | P3 平台补充：仅 BOSS + 猎聘 | https://github.com/loks666/get_jobs ；镜像 https://gitee.com/lok666/get_jobs | ✅ 已下载到 `upstream/get_jobs/`（gitee 镜像 `git clone --depth 1 --single-branch --branch main`；commit `624d34e`，2026-12-16；工作区 38,000+ 文件）。事后已删除其中的 `.git/` 元数据（160 MB），保留纯源码快照 | 官方 docs/guide/config.md 明确当前维护 Boss 和猎聘，51job/智联/拉勾已停止维护；产品仅用其 REST 配置写入点（`/api/ai/config`、`/api/boss/config`、`/api/boss/config/blacklist`、`/api/config`）。克隆退出码 128（索引校验告警），工作区源码与 docs 完整可读；未执行/修改其源码。 |

> **关于 Git Credential Manager 弹窗**：它来自下载时 21:57 那条残留的 `git ls-remote` 探针进程（读取 gitee 远程）；该探针进程与 `git-credential-manager.exe` 已结束。随后删除了 `upstream/get_jobs/.git/`，Job_finder 下不再有任何 `.git`，不会再因该远程触发凭据管理。运行 Job_finder 本身不需要 Git，也不需要任何 Git 凭据。
| `rockbenben/form-pilot` | P1 网申填表主力（只填不提交） | https://github.com/rockbenben/form-pilot | ❌ 未下载：GitHub 本机不可达（DNS→127.0.0.1 拒连）；gitee 镜像 404；registry.npmjs.org 超时；registry.npmmirror 可通但只作 npm 包源，无此 Chrome 扩展 | 产品只按 PRD §6.3 文档的 `formpilot-backup` v1 信封生成 JSON，由用户在浏览器扩展中导入；`formEntries` 内部形状待拿到源码后核对。 |
| `ZhiYuanLeo/zhaoxhao` 招招 | M4 仅截止表 + CSV 导出；云同步启动即确认关闭 | https://github.com/ZhiYuanLeo/zhaozhao | ❌ 未下载（GitHub 不可达，gitee 404） | 产品 M4 已支持手动/CSV 截止日兜底；不使用自动投递/验证码/语音/云同步。 |
| `INGLSH/jobs_autoDeliver` | P4 实验（不投主账号） | https://github.com/INGLSH/jobs_autoDeliver | ❌ 未下载（GitHub 不可达，gitee 404） | PRD 本身要求实验性质；初代产品未接 P4。 |
| `getsushi/sushi` | P2 海外 ATS 备用 | https://github.com/getsushi/sushi | ❌ 未下载（GitHub 不可达，gitee 404） | Q3 待确认且 PRD 仅列备用；初代未接。 |

## 下载方式证据

- 直连 GitHub（`github.com` / `raw.githubusercontent.com` / `api.github.com`）均失败（DNS 解析到 127.0.0.1 拒连或超时）。
- 当时可达：`gitee.com`（码云镜像）、`registry.npmmirror.com`、`download.deepseek.com`、`moeyy.cn`。
- gitee 仅收录 `loks666/get_jobs`；其余 4 个 PRD 上游在 gitee 返回 404，因此未强行拼来源；`upstream/get_jobs` 已完整检出供审查 REST 接口（实际核对到的接口见 `docs/guide/config.md`、`src/main/java/com/getjobs/application/controller/*.java`）。

## 未改上游记录

本产品只读取 `upstream/get_jobs/docs` 与 `src/.../controller/*.java`、`entity/*.java` 以确认字段与 REST；未写入、未启动、未 import 其源码库、未取其 DB/Cookie。`getjobs.db` 需用户从官方 Release 模板初始化；本机当前无该文件。
