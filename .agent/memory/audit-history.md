---
topic: audit-history
updated: 2026-12-17
owner: Auditor
---
# 审计历史（audit-history）

| 日期 | 范围 | 结论 | 产出 |
|------|------|------|------|
| 2026-10-16 | G51–G59 台账复验 + 前后端接缝 + agent 契约 + 安全 | 台账「全部闭环」**不成立**；发现定时报表零调用点、告警无出口、9 个设置字段不可达、MCP cp1252 崩、数据目录单源违规 | `docs/reports/G69-18-*.html`、`docs/验证记录-2026-10-16.md` |
| 2026-10-17 上午 | CI 80+ 次红灯根因 | 5 类成因（无诊断 / 泄漏线程 / Qt 引用环 / MCP 编码 / CI 自身编码） | `docs/验证记录-2026-10-17.md` §3 |
| 2026-10-17 下午 | 引用环 + Webhook + 清单 + 输入校验 + 压测 | 引用环已根治（含 `show()` 路径），移除 GC 安全网；Webhook 并发竞态已修 | `docs/reports/G69-19-*.html` |
| 2026-10-17 晚 | 独立审查（v9.4.2–v9.4.4）→ 整改 → 复验 | 5 个阻塞项 **全 PASS**；复验另抓 7 项（审计无锁 / 键名写错 / 守卫仍不 show 等），已全部整改 | `docs/验证记录-2026-10-17.md` §11–§12 |
| 2026-10-18 | 独立审查（v9.5.0）+ 复验轮（G69-21） | 2 阻塞（凭据随 origin 泄漏给镜像、测速按钮 TypeError）+ 8 Required 全部修复；复验再提 3 HIGH 并修复；顺带修退出 0xC0000409 与 CLI 事件循环误报 | `evidence/N11-review-fixes.json`、`docs/验证记录-2026-10-17.md` §14、`reports/change-report-2026-10-18-security-review.html` |
| 2026-10-17/18 | 计划文档二次审计 + 独立盲点扫描（G69-20） | 计划台账：12 已闭环 / 2 未闭环 / 1 不适用，`计划书/` 归档后删除；盲点扫描 15 项「写了但用户够不到」，修 8 项、登记 7 项 | `docs/archive/plans/20261017/archive-manifest.md`、`reports/change-report-2026-10-17-plan-audit.html`、`docs/验证记录-2026-10-17.md` §12 |
| 2026-10-24 晚 | **G79b 终局审计**（独立复验 G79 + 全量验收项真跑）：全量验证矩阵 19 项、3 个只读子代理（计划文档闭环 / G79 全轮 diff 审查 / 伪闭环与文档漂移扫描） | G79 第一批确实闭环，但**证据纪律有两处折扣**（慢集绿灯无持久化留档；`CLAUDE.md` §6 的 GC 过期结论未连带清理）；额外抓出 3 处真实缺陷：紧凑布局孤儿「编辑」按钮且被拉成 652px 通栏（含守卫只断言 1 条）、`test_check_latest_no_exe_asset` 同版本分支语义退化、`CLAUDE.md` GC 处置与代码矛盾 → 全部修复并变异实验红→绿；T-44/P2-9/v9.13 降级为「已过时（前提不成立）」 | `docs/验证记录-2026-10-24-G79b终局审计.md`、`evidence/G79b-final-audit.json`、`reports/change-report-2026-10-24-g79b.html`、`workflow_status.md` §30 |
| 2026-11-14 ~ 11-26 | Rev14–Rev22 各轮（引用环/无障碍/四轨验收/调度账本/崩溃归因等） | 各轮结论与证据登记于逐轮 `docs/验证记录-*.md`，不在此表复述（避免双重事实源） | `docs/验证记录-2026-11-*.md` 系列 |
| 2026-11-30 | **Rev23 终局审计轮**：UIUX 计划 B4/B5 落地 + v9.25.0 发布 + 技能与记忆复核 + 外部实践 backlog（explorer 子代理）+ 发布证据链复审（reviewer 子代理） | B4/B5 闭环（独立审查 Approve，3 建议收口）；发布链证据全部交叉一致（CI 双 run success / Release 服务端与独立下载 sha 双验 / 下载 exe 真实启动）；无 P0/P1 | `docs/验证记录-2026-11-30-Rev23.md`、`evidence/rev23-b4b5.json`、`reports/change-report-20261130.html` |
| 2026-11-30 | **计划文档闭环审计第二轮**（doc-auditor 子代理独立审计）：4 份候选文档（计划文档审计-2026-11-01 / 验收与缺口盘点-2026-11-05 / 验收矩阵-Rev15 / 真机验收清单-Rev18）逐条建台账 + 抽样回源 | 4 份**全部保留**，可安全删除清单 = None（历史快照 ×3 + 活跃人工台账 ×1）；3 处真实缺陷当轮整改（Rev7 归档路径/行数引用错、真机清单 prune 步骤仅 CLI、known-issues #9 尾注过期）；尼尔森规范死链清零并升格 `docs/usability-guidelines.md`（R5-5/U-16/U-2/U-3 状态同轮同步，缺口索引清零，剩 beads 真机项） | `docs/计划文档审计-2026-11-30.md`、`docs/usability-guidelines.md`、HTML 报告 §9（测验 12/12） |

## 审计方法沉淀

1. **对照实验**优于推理：本机绿 / CI 红 → 做干净检出。
2. **判定性守卫**优于「跑一遍没崩」：如「`del w` 后 `weakref` 是否已失效」。
3. **压测**能抓到单线程永远绿的问题（幂等竞态）。
4. **独立审查**必须复验「修复本身」；本轮 10 个缺陷里 4 个是「声称已完成但证据不支持」。
5. **涉及远端状态的结论先 `fetch`**（tag 断档就是未 fetch 的误判）。

## 2026-10-19 G71 队列可观测性 / 事件流 / 诊断包（v9.8.0）

- 范围：新增 `event_bus/errors/batch_state/diag_bundle/retry_panel/event_panel/engine_factory/download_layout`；
  修改 `http_api/engine/retry_queue/atomic_io/progress_file/git.service/main_window/settings/onboarding/help/failure_panel/i18n`。
- 独立审查：`python-reviewer` 无 Critical，5 Required（R1 无限重投、R2 @tag 计数覆盖、
  R3 诊断包泄露本机路径、R4 GUI 启停阻塞、R5 禁用态假成功）全部关闭；7 Suggestions 已处理。
- 验证：ruff/mypy 通过；G71 定向 54 OK；相关回归 142 OK；快集 1316 tests / 0 failures / 0 errors / 81%。
- 真实 E2E：`scripts/e2e_smoke.py` PASS；CLI `--json` 空输入 rc=2、version 9.8.0。
- 未闭环：B4 仓库知识索引、B5 MCP annotations/outputSchema、B6 真实浏览器/真机点击。
- 发布：commit `33f5e64` → main；tag `v9.8.0`；Release id `417169620`；CI 7/7 success。
- 发布证据：`evidence/G71-observability.json`、`evidence/G71-health-check.json`、`evidence/G71-release.json`。

## 2026-10-19 G72 加固（v9.8.1）

- 来源：独立调研 agent 的 8 条 backlog；实施 7 条（日志落盘打码、redact 变体、
  原子写 mkstemp/winerror、诊断包并发/上限、重试 jitter/批量、SSE Last-Event-ID/背压、订阅者指标）。
- 未实施：DLQ 可视化（下轮）。
- 验证：ruff/mypy 通过；G72 16 OK；G71+日志+打码+重试 107 OK；快集见验证记录。

## 2026-10-20 G73 DLQ 重新入队（v9.8.2）
- dropped 记录补全 spec 字段；`requeue_dropped` 重置 attempts 并立即到期。
- 重试面板新增「显示已放弃」与「重新入队选中」。
- 验证：G73 3 OK；定向 103 OK；快集见验证记录。

## 2026-10-21 计划文档产出一轮（仅文档交付，未改代码）
- 范围：只读扫描 + 文档产出（基线 `0018628`，版本 9.8.3）。**未修改任何代码/配置/测试**。
- 现测事实：`gcm/` 79 个 `.py` / 23,284 行；`gcm/ui/main_window.py` **2704** 行
  （`docs/architecture.md` §4 登记 2648 → 已漂移）；`tests/` 133 个文件
  （`README.md` 写 130）；`ci.yml:23` 的 `COVERAGE_FAIL_UNDER: 84` 是死值（被 `:75` 覆盖）。
- 新发现（登记为缺口，非缺陷声明）：**11 处「实现了但用户够不到」** ——
  6 个设置字段只读不写（`clone_timeout` / `minimize_to_tray` / `watchdog_silent` /
  `sched_report_format` / `post_clone_hook` / `quick_repos`）、`ScanWorker.progress` 半接线、
  `check_latest_with_sha` / `is_data_dir_private` / `migrate_data_dir` 零生产调用、
  `manage_model` 两个信号只 emit 不 connect。
- 产出：`docs/计划书/README.md`（目录生命周期纪律）+ `docs/计划书/下一步改进指南.md`（两者已于 2026-10-25 归档至 `docs/archive/plans/20261024/`）
  （P1 5 / P2 6 / P3 6；方案 5 个；任务 T-01…T-18；含待执行验收项）。
- 验证：`python -m unittest tests.test_g67_docs_freshness` → `Ran 11 tests · OK`
  （首轮失败 2 条，因文档引用已删的限流模块路径；改文档后全绿，守卫未动）。
  未跑快集/构建/真机 —— 文档模式，不得声称通过。
- 未闭环：4 项需用户决策（四字段补 UI 或删、`post_clone_hook` 是否开放 UI、
  数据目录隐私入口、本地 API 一次性 token）。

## 2026-10-23 G75 收口计划（仅文档交付，未改代码）
- 范围：识别「工作区里的 G75 半成品」并把它排成可验收的收口任务。基线 `0018628` / 9.8.3，
  测量时刻 10:48–11:05；**期间工作区被并发修改**（modified 9→13 个），故数字均为测量点。
- 现测事实：`ruff check gcm` **6 error**（I001×2/F841×2/UP037/F401）；`mypy gcm` **2 error**
  （`status_strip.py:152,154` None+int）；定向回归 **242 条全绿**（68 + 174）；
  `progress_table.py` **848 行**（新破 800 红线）；`gcm/` 84 文件、`tests/` 134 文件；
  `docs/architecture.md` §4 行数表三项漂移且「3 个文件超 800」实为 **4 个**。
- 新发现：`@pyqtSlot(int,str)` 装饰器错位到零参 `_strip`（`gcm/ui/progress_table.py:430`，
  当前不可达但可再生）；`typography.apply_type` 零生产调用；`gcm/ui/palettes.py:15` docstring
  引用尚不存在的 `test_g75_visual_system`；齿条（`status_strip`）与 `progress_table.batch_total_lbl`
  并存，与 UI 计划「合并」口径冲突且无决策记录。**正向**：齿条/pill 均已真实接线（非空壳）。
- 产出：`下一步改进指南.md` Rev 3（P1 8 / P2 11 / P3 7；T-19…T-33，现归档于 `docs/archive/plans/20261024/`）+
  `下一步改进指南-R2-20261021.md` 留档 + `README.md` 索引更新 +
  `tasks/riper5_20261023_1105.md`。
- 验证：`tests.test_g67_docs_freshness` → `Ran 11 · OK`（守卫未动）。未跑快集/覆盖率/构建/真机/CI。
- 未闭环：D6 齿条与总览条去留 · D7 4 个设置字段补 UI 或删 · D8 基线 PNG 入库或忽略 ·
  D9 本地 API token（需授权）。下一轮入口：T-19（门禁清零）→ T-24（登记同步）。

## 2026-10-23 G75 UI 视觉系统落地（v9.9.0，已改代码）
- 范围：把当时的 `UI视觉系统重构指南.md`（T-UI-00…T-UI-10，已随 2026-10-25 归档进 `docs/archive/plans/20261024/`）真实落地并发布。
- 结构：`theme.py` 598→314 行，拆出 `typography`(107) / `palettes`(211) / `qss_build`(262)；
  新增 `status_strip`(224) / `status_pill`(162) / `batch_overview`(90) / `result_labels`(62)；
  `progress_table` 848→799 行（回到 800 线内）。超 800 仍为 3 个：main_window 2725 / service 1768 / engine 1169。
- 修掉的真实缺陷（本轮现测）：①强调色预设只影响 QSS → 批次条旧蓝、行内条新青（加 `apply_accent_preset`）；
  ②nord success 4.23:1 未达 AA → 4.70:1；③失败汇总操作列按钮被 `::item` padding 裁字；
  ④`@pyqtSlot` 错位到零参 `_strip()`；⑤`theme="auto"` 时 `apply_theme("auto")` 退化为 deep。
- 验证（全部真实运行）：ruff 0 error · mypy Success(85 文件) · test_g75_visual_system 43 项 OK ·
  UI/主题/i18n 回归 172 项 OK · 快集 **1392 tests / 0 fail / 4 skip** · 覆盖率 **82%** ·
  PyInstaller 构建 OK · portable zip 79,691,506 B · health_check `version=9.9.0 started_ok=true` ·
  打包 exe 真实 E2E：clone→`action=cloned`，复跑→`action=fetched`，HEAD `7fd1a60`。
- 未做（不得读成完成）：3 处 QPropertyAnimation 编排、删除逐行消隐（D4，属功能回退需用户拍板）、
  进度条 25% 刻度、设置表单全角冒号（P3）。逐条见 `docs/archive/plans/20261023/archive-manifest.md`。
- 证据：`evidence/G75-ui.json` · `docs/验证记录-2026-10-23-G75UI.md` · 截图 `reports/ui-baseline-983` ↔ `reports/ui-g75`。

## 2026-10-23 G75 视觉系统 + G76 接线收口（v9.9.0，已落地）
- **G75**（前半轮由并发会话落地，本轮收口）：`theme.py` 598→314 拆为 `palettes`/`typography`/`qss_build`；
  七级字号 + 三字族（Bahnschrift/雅黑 UI/Cascadia Mono）；四套色板重制（Ink/Paper）+ `cta/on_cta/glow`；
  状态形状编码 `status_pill`（QPainter，不用字符符号 —— G74 的 tofu 教训）；仪表齿条 `status_strip`；
  批次总览 `batch_overview`、结果文案 `result_labels`（各成模块，`progress_table` 848→799）。
- **G76**（本轮）：6 个「只读不写」设置字段补写入侧（`minimize_to_tray` / `clone_timeout` /
  `post_clone_hook` / `watchdog_silent` / `sched_report_format` / `quick_repos`）；扫描进度确定态；
  更新提示附 SHA256；数据目录私密性显示 + 迁移入口（拒绝在跑任务）；`manage_model` 死信号接统计行。
  新增 `gcm/ui/settings_actions.py`（SettingsWiring 用**弱引用**持有面板，避免引用环）。
- 启动后立即发现的回归：`scripts/bench_g70_ui.py` 引用已迁走的 `theme._QSS_CACHE` → 已修（改为 `qss_build`）。
- i18n 教训：状态列「跳过」与首启向导「跳过」按钮共用一个 key → EN 只能二选一，且 ruff F601 报重复键；
  拆成独立键「已跳过」（EN `Skipped`）。**新增状态文案先查是否已有同名 key**。
- 验证：ruff/mypy 绿（86 文件）；`test_g76_wiring` 23；定向 234；快集 **1415 绿**、覆盖 **82%**；
  源码级 git E2E PASS；**打包 exe 真实 GitHub E2E**（cloned → fetched/已是最新）；基准 500 行 26.82ms；
  截图 38/38；构建 exe 41,340,204 B + zip 79,756,248 B；健康检查 version_match 9.9.0。
- 未闭环边界：本机 Windows 慢集、CI 三平台、真机 125% DPI 目检、数据目录真实搬移（均已在台账披露）。

### 追加（同轮发布结果）
- CI 第一次（`fa33ebc`）**5/7**：macos/ubuntu 的 fast suite 各 1 例红 → 根因是迁移目标写死 `%APPDATA%`，
  POSIX 上功能不可用（真实缺陷，不是测试问题）→ 修成跨平台目标目录（`%APPDATA%`→`$XDG_DATA_HOME`→`~/.local/share`）。
- CI 修复后（`07fc51c`）**7/7 success**；`v9.9.1`（`c4e647f`）**7/7 success**（run 39899957217）。
- 发布：`v9.9.0`（id 421433715，已被取代，body 已加说明）→ **`v9.9.1`**（id 421450820）
  exe 41,343,506 B sha256 `9ddc54b1…`、zip 79,761,826 B sha256 `37c69482…`，服务端 sha256 核对一致；
  打包 exe 真实 GitHub E2E：`action=cloned`、version 9.9.1。
- 教训入库：**平台路径分支必须在 `unset APPDATA` 下复跑**（本地 Windows 全绿 ≠ 功能可用）。

## 2026-10-23 G75 收口（v9.9.2）
- 补最后一项视觉缺口：`progress_delegate.tick_positions()` + 25/50/75% 刻度（3 项单测）。
- 补齐上一轮未跑项：Windows 慢集 129/OK、`bench_g70_ui` 基准、`启动Git-clone-Max.bat` 实跑、
  CLI 退出码 0/1/2 与 MCP 3、更新链路对**真实 Release** 三分支、T-33 连跑 10/10。
- 修一处**测试与实现不同步**：G76 把更新弹窗搬到 `gcm/ui/update_flow.py`（模块级 import QMessageBox），
  而 `test_g66_patch` 仍只 patch `main_window.QMessageBox` → 确定性红；已补打桩（生产代码未动）。
- 已知环境限制：本机 TLS 代理会打断 Python `urllib` 与 git schannel（`UNEXPECTED_EOF`），
  故更新检查的 urllib 直连路径无法本机实测，改用 requests 取真实 JSON 替换传输层。
- 发布：`v9.9.2`（Release id 421490075）；CI run 39905267408 **7/7**；本地快集 1421/0/4 skip，覆盖 82%；
  产物 exe 41,354,950 B（sha256 `c70a48a8…`，服务端校验一致）/ zip 79,779,525 B；
  打包 E2E：cloned → fetched（HEAD 7fd1a60）。**未做**真机 DPI 目检与"点击更新后真的打开浏览器"。

## 2026-10-23 独立审查与 v9.9.3（无功能新增）
- 独立只读 reviewer（第 3 个；前两个随会话重启被回收）→ **Approve**，无 Critical。
- 关闭 3 条 Required：①删测试里的「给 update_flow 打桩」死分支（该模块无模块级 QMessageBox，
  靠 `_msgbox()` 运行期取 main_window 的）②E501 折行 ③`_update_checking` 复位提到延迟 import 之前（防永久失效）。
- 采纳 4 条建议：AST 作用域断言（已变异验证能红）· `_msgbox()` 进 try · `check_silent` 补 G67-9 理由 ·
  未知进度不画刻度 + 删三连空行。未采纳 1 条（`test_g76_wiring` 巨型 with → ExitStack，纯可读性）。
- 教训：**给"抽出去的模块"打桩前先确认它有没有模块级符号**，否则写的是死分支还自认为加固了。
- 发布 `v9.9.3`：exe 41,358,954 B（sha256 `d68cc4ca…`，服务端校验一致）/ zip 79,788,175 B；
  health_check version/archive_version 均 9.9.3；打包 E2E cloned→fetched；本地快集 1421/0/4 skip/82%。
- 自查发现并修复真实缺陷（v9.9.4）：`quick_scroll` 写死 38px 而 chip 需 42px → 底部 4px 被裁，
  1440×900 标准模式即可见（早先误记为"仅 125% 缩放"，已更正 known-issues）。
  修法 `sync_quick_scroll_height()` + 两处重同步；守卫 `tests/test_g78_quick_scroll`(3)。
  发布 v9.9.4：exe 41,361,913 B（sha256 `5e607063…`，服务端校验一致）/ zip 79,792,364 B。
- 事故/教训：`git add -A` 一度把 38 张截图（3.5MB）带进仓库，已用 `git rm --cached` 移出并把
  `.gitignore` 收敛为 `reports/ui-*/`（不 force push、不改历史）。
- 阻塞（外部）：GitHub Actions 自 07:24 UTC 起对 `2f4e06e` 的 run **pending 41min 零派发**，
  `faa33f4` 的 run queued 1h25min；status 页显示 operational。并发会话新增的
  `concurrency{cancel-in-progress:true}` 已把旧 run（含 afb92e2/d2ec841）**全部取消**，
  因此 v9.9.3/v9.9.4 两个发布提交**没有 CI 结论**。不得声称 CI 通过。
  最后一次真实 CI：d69d229 / e5ab085 / ff1c3f0 / 57b31a9 各 7/7。

- **2026-10-24 · G79 工程治理与配置真实性收口（v9.10.0）**：用户拍板走「治理优先」。
  本轮现测新事实：`Settings` **65 个字段里 `depth` 是唯一零读取者**（随 `asdict` 落盘、
  真实 `data/settings.json` 里确有 `"depth": 1`，但全库 `.depth` / `getattr(s,"depth")` 均为 0）。
  更严重的是**守卫一直绿**：`TestG69_18NoZombieSettingsFields` 把任意 `ast.Name` 当引用，
  被 `gcm/app/diag_bundle.py::_redact_obj(value, depth=0)` 的参数名放行。已收紧口径并
  **先红（精确点名 `depth`）后绿（删字段）**。同时：`reports/ui-audit-final/` 38 张 PNG
  （3.6 MB）出索引（`git ls-files reports/` 46→8）+ 补 `.gitignore`；删根目录 `z.png` 与
  占位 `cli.py`；新增 `tests/test_g79_repo_hygiene`(9)。验证：ruff 0 / mypy Success(87) /
  快集 **1438·0fail·4skip·82%** / 慢集 **129 OK 68.9s** / `e2e_smoke PASS` /
  打包 E2E `cloned→fetched`（HEAD `7fd1a60`，origin 回源站）/ 无效输入 exit=2 /
  健康检查 version_match 9.10.0 · started_ok。
- **更正（同日）**：上一条「阻塞（外部）：GitHub Actions 不派发」**已解除** ——
  最新 HEAD `7097209` 的 run **39922315053 为 7/7 success**（completed 2026-10-23T11:35:03Z）。
  仍未核实的只剩 Actions 分钟额度（需登录账单页）。
- **教训（新）**：**发版就是一次回归测试**。把 `9.9.9` 写死当「更高版本」的断言
  （`tests/test_g44_url_updater.py`、`tests/test_extra.py`）在升到 9.10.0 后立刻红 ——
  与「绝对日期表达相对语义」同类，已改为按当前主版本 +1 动态推导。
  **更正（2026-10-24 G79b）**：上一句当时**只对了一半** —— G79 实际只修了
  `test_g44_url_updater.py`；`test_extra.py::test_check_latest_no_exe_asset` 里的 `v3.0.0`
  **没改**，它变成「拿更旧版本当同版本」，同版本分支再没人覆盖而断言仍绿（断言强度悄悄退化）。
  该处已由 G79b 改为按真实 `__version__` 动态构造。**教训：修「同一类问题」时要全仓搜同类写法，
  只修眼前那一处等于把风险留在原地。**

## 2026-11-01 v9.12.0（Rev7 C1 批 + 终局收口审计）

- **审计范围**：C1 批 13 项 + 执行期新发现 2 项 + 独立审查轮 2 阻塞/4 Required；
  外加**计划文档闭环审计**（全仓 108 个 md，22 个候选）。
- **抽查方法**：AST 25 条断言（不认注释）+ 运行期 80 例 + `doc_drift_check` + 三平台 CI + Release 下载复验。
  结果 **25/25 通过**。
- **计划文档结论：删除 0 个**。Rev7 仍有 C2–C6 共 27 项未闭环 → §10.4 前提不满足；
  4 个归档 manifest 是证据不可删；活 SOP/模板/设计记录 4 个；并行会话的未跟踪文件 1 个不处置。
  → 详见 `docs/计划文档审计-2026-11-01.md`。
- **本轮最危险的发现**：**开启一条本来短路的分支**（并发记忆读侧）会引入静默退化 ——
  状态文件一直被无条件写、却从没被读，开启读之后「降到 1」会被永久记住。
  教训：只被读了一半的状态文件，比完全不读更危险（`decisions.md` D39 同源）。
- **审计脚本自身误报 1 次**：文本匹配命中了"注释里对修复的描述" → 改 AST。
  **D-05（守卫用 AST）对审计脚本自身同样适用。**
- **独立审查反转 1 次**：按审查「建议的修法」执行会关掉既有契约；
  按它「指出的事实」执行才对（`test_g67_closure` 打回）。
- 产出：`docs/验证记录-2026-11-01-v9.12.0.md`（9 节）· `docs/计划文档审计-2026-11-01.md` ·
  `reports/change-report-2026-11-01-v9120.html`（含 8 题测验）· `evidence/C1.json` + `C1-health.json`。

## 2026-11-06 · Rev14 收尾轮审计结论

- **范围**：`gcm/ui/` 适配与无障碍（layout / download_layout / progress_table / manage_panel /
  a11y / focus_order / skeleton / offline_indicator / motion / empty_state）、引擎 `launch()` 跳过分支、
  发布台账。
- **方法**：真实运行（3 类调用 + 真实 GUI E2E + 4 档 DPI 子进程）+ 1 名只读审查（新模块逻辑）。
  第二名审查（既有文件回归面）**因 API 流中断未完成**，如实记为未审。
- **抓到并修掉**（都是"看起来对、实际不通"）：Tab 被 `QPlainTextEdit`/`QTableView` 吞掉；
  `effective_name` 把输入值当无障碍名；`install_row` 只用 `setItem`（对不存在的行静默空操作）→ 预填行一直白做工；
  引擎 `_mark_done` key 口径与预检不一致；`launched==0` 后状态栏被「并行同步中」覆盖。
- **三条过期记忆**：#7 MCP 作业机制 / #8 `backup_to` 原子性 / #9 健康分 tooltip —— 代码早已闭环，
  记忆没更新。教训同 D31：过期结论会派生一整轮无效工作。
- **自己引入并已修**：`XS_MAX_HEIGHT` 误引用折叠阈值（XS 语义被静默改成 h<720）；
  批量 `tr()` 包装误删 33 处**原有**合法包裹（英文模式实测暴露，已按索引版本复原）。
- 产出：`docs/验收与缺口盘点-2026-11-05.md` · `docs/验证记录-2026-11-05-Rev14.md`（§8 三段）·
  `evidence/rev14.json` / `rev14-dpi.json` / `rev14-quiz.json` ·
  `reports/change-report-2026-11-06-rev14.html`（含 10 题测验，10/10）。

## 2026-11-26 · Rev22 发布后补审计两轮（HEAD 671938f → efc4155 → +2 修复）
- **第一轮（补审计）**：ruff/mypy/DRIFT/快集 2447/截图 38/CLI 契约全绿；计划文档 4 份保留零删除；产物 commit `efc4155` 已推。
- **第二轮（挂机收菜）**：对抗审查发布后唯一生产变更 `exc_dump`，抓 2 真问题并修——
  ① 线程 hook 把 SystemExit 记成未捕获异常（违背 CPython「silently ignored」语义）；
  ② 「Qt 消息已归档」是文档谎（从未安装 handler）→ 注入式 `install_qt_message_handler`（qFatal 遗言；
  G80 边界不破；文件+控制台同文案打码）。快集红→绿两跳：vulture 死参数 + test_main fake 缺符号，
  均自查引入当轮修复；终态 **2451 例 0 失败 / 81%**。
- **教训**：① 新增跨模块导入行 = 触发所有 sys.modules fake 注入点的契约（test_main fake 必须同步，
  与 671938f 的 instance_bus 是同类第二例）；② vulture ≥80 门禁会抓「接收但未使用」的参数，
  删参数/删符号前先本地跑 `test_g84_quality_gates`；③ GUI 入口层改动用「临时数据目录真实执行
  main() + 自动 quit」冒烟，比断言调用形状更可信（本轮真实捕获了 QFontDatabase 警告）。
- 产出：`evidence/rev22-head-audit.json`、`evidence/rev23-harvest.json`、
  `docs/验证记录-2026-11-26-Rev22-补审计.md`（两轮）、
  `reports/change-report-20261126-harvest.html`（9 题测验 9/9）、backlog §8、beads `q0j`/`b1j`/`7bo`。

## 2026-12-16 · Rev26 终局审计轮（v9.27.2 发布 + 发布后 CI 修复 + 账本资产收口）

- **范围**：Rev26 交付项（`_repository_state` 五态 / `_update` 真实形态路由 / 单调时间预算 + `CAT_BUDGET` /
  下载文件校验后台线程 / CI tag 触达 packaging）+ 四轨验收 + 四域独立复审 + v9.27.2 发布 + 发布后 CI 修复链。
- **交叉复验（本轮实跑）**：`git diff f3124f8..bbb9b97 -- gcm/` = 0 行（发布二进制即当前 `gcm/` 源码，发布后 4 个提交只动
  `scripts/` 与测试/文档）；`docs/验证记录-20261216.md` 引用的 21 个 evidence 文件逐一存在；Release v9.27.2 非 draft、
  双资产 API digest 与本地/独立下载 sha256 三方一致；下载 exe `health_check` `started_ok` smoke 2305ms；
  main CI run 49802847958（2fbabcf）与 49806736830（bbb9b97）连续两轮全绿。
- **本轮发现的账本缺口（P2/P3，无代码 P0/P1）**：① `workflow_status.md` 仍以 Rev25.1 为当前事实源，未登记 Rev26；
  ② `audit-history.md` / `verified-scope.md` / `optimization-log.md` / `decisions.md` 缺 Rev26 条目；
  ③ 无 Rev26 HTML 变更报告与测验；④ `four-track-acceptance.md` 未沉淀本轮 CI 诊断三坑；⑤ 无本轮外部实践 backlog。
  以上全部当轮补齐（见下「产出」）。
- **发布后 CI 事故（已修复，留档）**：tag run 49776126199 `packaging` job 在
  `gen_winget_manifest.py --check-version` 打印中文 `[OK]` 时因 Windows 英文 runner cp1252 stdout 抛
  `UnicodeEncodeError`（校验本身已通过）→ 2d84c27 强制 UTF-8；main run 49776114575 另有两红：
  macOS 反证对照 `test_control_fixed_tmp_name_loses_updates` 半截 JSON `JSONDecodeError` → 2d84c27 按「已观察到数据丢失」处理；
  windows-latest 快集在 `test_themes` 第二用例后静默 exit 1（rev25.1 起偶发）→ 38e87ef 槽异常打印钩子（无效）
  → 2fbabcf `QT_FORCE_STDERR_LOGGING=1`（Qt 无控制台时 qWarning/qFatal 走 OutputDebugString，abort 无遗言；本地 qFatal 验证变量生效）
  → main 连续两轮全绿。tag `v9.27.2` 因 Immutable Releases 不可移动，该 tag run 保持红（已登记 known-issues）。
- **教训**：① CI 上「静默退出且无 traceback」优先怀疑原生 abort/qFatal，先让日志可见（`QT_FORCE_STDERR_LOGGING=1` + 槽异常钩子）
  再谈根因；② PyQt6 6.11 回调内未捕获异常默认静默终止进程（本地 exit 127，CI 报 exit 1）——
  装 `sys.excepthook` 后 PyQt 改为调用它并继续；③ 发布脚本的发布后下载校验会撞 404（传播延迟），独立下载复验是权威口径；
  ④ 断言里 `json.loads` 反证对照必须容忍半截 JSON，否则平台时序差异会把它变成红灯。
- **产出**：`workflow_status.md` Rev26 节、`.agent/memory/{audit-history,verified-scope,optimization-log,decisions,known-issues,tested-scope,change-index}.md`、
  `docs/验证记录-20261216.md` §5、`reports/change-report-20261216-rev26.html`（10 题测验）、`evidence/rev26-quiz.json`、
  `docs/plans/agent-backlog-20261216.md`、`.agent/skills/four-track-acceptance.md` 新增 CI 诊断坑。

## 2026-12-17 · 终局审计第二轮（5 审计代理并行 + 对抗核验 31 条全确认）
- **范围**：计划/验收/清单文档闭环度、Rev26 审计资产声明核验、最近 4 提交零容忍复审、技能/规则/记忆、真实命令复核。
- **真问题（已修）**：
  - `gcm/http_api.py` `GcmApiServer.allow_reuse_address = sys.platform != "win32"`：Windows 上第二个 `--serve` 与第一个同时绑定同端口（quickstart 承诺「端口占用 exit 2」不成立）；守卫 `test_second_server_same_port_rejected` + 负控复现；changelog 碎片 `serve-duplicate-bind-win32.fixed.md`。
  - `scripts/select_tests.py` 入口 stdout/stderr 强制 UTF-8：windows-latest advisory 步骤曾抛 `UnicodeEncodeError` 丢 `run_unknown` 行（continue-on-error 掩盖）；守卫 `test_cp1252_console_does_not_break_cn_output`；碎片 `select-tests-cp1252-utf8.fixed.md`。
  - 文档/账本：`docs/RELEASE_CHECKLIST.md` 截图 34→40 张、§1c 补 `5vj.3`/`y94`；`真机验收清单-Rev18.md` 3.4 限定为 light/deep + 新增 4.5 soak 行；`agent-backlog-20261216.md` C4「11→6 处」/359 行快照/头注 C2 状态；`agent-backlog-20261201.md` C2 标已交付 v9.27.0；20261130/20261126 backlog 头注状态回填；`weekly.md` 补 W51 Rev26；`计划书/UI-…-20261211.md` 回填文件校验线程化；`20261109/archive-manifest.md` 补缺口更正（汇总文档不存在）。
  - 声明修正：`docs/验证记录-20261216.md` V5（TOTAL 81% 归 CI run 49814105071 ubuntu 日志，本机 r2 log 无 TOTAL 行）、V9（resources 5 项；9.27.2 重跑刷新 `realcalls-rev17.json`/`rev21-quickstart.json`，握手 v9.27.2）、V11（task 字段名沿用备注）、D2 误报计数（3 P2 + 3 P3 + 1 r2 注记）；HTML 报告覆盖率出处同步。
  - 技能：8 个技能（add-new-api / add-new-feature / release-checklist / incident-rollback / verification-matrix / code-review-checklist / project-audit-sop / high-concurrency-checklist）补齐 README 声称的章节骨架（适用场景/前置读取/验收/证据要求/回滚/常见坑）；`release-checklist`/`incident-rollback` 修正 Immutable Releases 下「可删除重发/撤回 Release」的过期说法。
  - 规则：`.agent/rules.md` 补「先读技能索引」「零容忍审查」「禁止大幅重构」「回滚留痕」；`AGENTS.md` 最低阅读扩为 CLAUDE.md §0/§5/§6 + rules 全文 + memory 四文件 + skills README。
  - 记忆：`known-issues.md` 补 C6（更新器 zip digest 取错哈希）与 windows 快集复发/`_TracingResult`；`tested-scope.md` 头注/历史标题清理 + 追加 12-17 节；`workflow_status.md`（本地）修正 windows 失败归属（两次均在 051f602 run 49821272172；3d817c8 的 windows 一次过）。
  - beads：`7bo` 实已随 v9.26.0 交付 → closed；新增 `3lm`（windows 静默退出）、`268`（更新器 zip digest）。
- **反驳记录**：WF-1（技能检查记录）经核验不成立（Rev20 节属历史快照，Rev23 已记录 12 技能结论）；其余 30 条 confirmed。CI-1/VERIFY-1 为既有代码真缺陷，本轮修复。
- **产出**：`docs/验证记录-20261217.md`、`changelog.d/{serve-duplicate-bind-win32,select-tests-cp1252-utf8}.fixed.md`、`reports/change-report-20261216-rev26.html` 修订、`evidence/{realcalls-rev17.json,rev21-quickstart.json}` 刷新。

## 2026-12-17 · Rev27 / v9.27.3（C6 修复 + 独立审查 + 发布）
- **范围**：beads `268`（backlog C6）实现与发布前独立审查：Workflow `rev27-v9273-release-review`（correctness / tests / docs-release 三维并行 + 逐条反驳式核验，5 agent）。
- **审查结论**：correctness 0 条；tests 2 条（1 major + 1 minor）；docs-release 5 条（均 minor）—— 7 条全部确认成立并修复。
  - major：C6 新测没覆盖生产路径（`digests_out` 只在注入 fetcher 分支被测；`check_now` worker→`on_checked` 接线未测）→ 补 `test_default_path_fills_digests_out_without_fetcher`（mock `urllib.request.urlopen`）与 `TestCheckNowDigestsWiring.test_worker_digests_reach_last_release_digests`；负控 4 项全红。
  - minor：同名优先级夹具无法区分同名/扩展名回退且反斜杠路径 POSIX 失效 → 加排序更靠前的同扩展名资产 + `tempfile` 路径；`change-index` 计数 9→8 / 15→17；`test_ledger` S53 17→23；`RELEASE_CHECKLIST` 校验例数 17→25；backlog 第 33 行旧总结；`evidence/exe-e2e-rev27.json` 宿主路径脱敏。
- **教训**：①「有 digests_out 测试」≠「生产路径有测试」——默认网络分支（`fetcher=None`）必须单独 mock `urlopen` 覆盖；② 同名/扩展名回退夹具要让两条路径给出**不同**期望值才有区分度；③ 证据 JSON 含宿主绝对路径会随 commit 公开，生成后要脱敏。
- **发布**：`9eaad14` → main CI 49912372989 success → tag `v9.27.3` CI 49914759920 success（首次 tag 打包绿）→ Release 485518023 → 独立 gh 下载双资产 sha 与 API digest 一致、下载 exe smoke 1802ms；bead `268` closed（51 项：45 closed / 5 open / 1 in_progress）。
- **产出**：`docs/验证记录-20261217-Rev27.md`、`evidence/{rev27-c6-realdata,exe-e2e-rev27,ui-click-rev27,rev27-download-verify,v9273-health-*,rev27-coverage.txt,rev27-ci-main}.json`、`changelog.d/_archive/9.27.3/`（4 碎片）。
