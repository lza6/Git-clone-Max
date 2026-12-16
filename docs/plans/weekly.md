# 周报（docs/plans/weekly.md）

> 按周追加，一条任务一段。只记事实与证据指针。

## 2026-W48（2026-11-23 ~ 2026-11-29）

- **2026-11-26 · 仅文档交付：下一步改进指南（Rev21 候选路线）**
  - 基线：v9.22.0（tag `2ccbe19`），工作区 clean `14806f4`，DRIFT 0，开放 beads 仅 `13k`/`cuz`（硬件人工项）。
  - 产出：`docs/plans/下一步改进指南.md`（含现状基线、P0–P3 问题清单、三方案对比、v9.23.0 路线、P21-1..5 原子卡、TDD/验收矩阵、风险回滚、清理清单、技能检查、AI 提示词建议、待执行验收项 V1–V9）；`docs/plans/riper5_20261126_002538.md`。
  - 关键发现：`scripts/dev_metrics.py` 的 `ACCEPTED_OVERSIZED` 缺 `progress_table.py`，与测试登记不同口径（自报一致=False）→ P3-I4，建议随 9.23.0 一行级修复 + 单一来源化守卫。
  - 未执行（按模式约定）：所有测试/构建/发布命令；均已写成待执行验收项并附证据要求与回滚。
  - 待用户拍板：v9.23.0 范围（方案 1+2 或仅 9.22.1 patch）；v9.24.0 候选（3a 知识索引导出 / 3b 无障碍工程化）。

- **2026-11-26 · Rev21 执行计划交付 + 用户拍板**
  - 产出：`docs/plans/Rev21执行计划-20261126.md`（自包含执行版；先复核《下一步改进指南》未过时后继承其结论）。
  - 拍板：D1 v9.23.0 全量（P21-1+2+3）、D2 P21-3 纳入、D3 v9.24 候选都不做。
  - 验证：`doc_drift_check.py` DRIFT 0；`test_g67_docs_freshness` 11 例绿；引用路径与行数全核对（progress_table 808 / main_window 3597 / settings_groups 800 / repo_db 766）。
  - 状态：待执行——用户过目后按执行计划 §3 领卡。

- **2026-11-26 03:41 · v9.24.0 发布（B 批 + Rev21 工具链）**
  - commits：`0117ef9`（B 批五批能力 + Rev21 工具链）→ `3a1f64f`（release）→ `a203e04`（发布记录回填）；tag `v9.24.0`。
  - B 批：instance_bus / path_guard / startup_recovery / catalog 等恢复与防呆模块；except 预算 797→823 一次性登记（pass-only 未涨）。

- **2026-11-26 · Rev22 终极审计轮 + v9.24.1 修复版**
  - 发现与修复：
    (1) **统计中心关闭闪退（0xC0000409）**：聚合线程 `finished→deleteLater` 后 wrapper 已删，`closeEvent` 里 `t.isRunning()` 抛 RuntimeError → PyQt6 abort。这同时解释了截图审计脚本长期在 `dialog_statistics` 之后中止、后 4 个对话框从未被截到。修复：`sip.isdeleted` 防御 + `wait()` 无超时；守卫 `tests/test_rev22_fixes`。
    (2) **历史按钮 U+25BE 无字形（tofu）+ 管理表 4 个列头 i18n 键双缺**（作者/仓库、上次同步、HEAD、历史；`tr(变量)` 是 i18n 守卫声明过的盲区）。修复：纯文本按钮、补 4 键、AST 字形守卫 + 列头键守卫。
    (3) **winget 清单 sha256 漂移**（快集 `test_g80_winget_manifest` 红，v9.24.0 发布漏步）→ 按产物重生成，`--check` exit 0。
    (4) sparkline 主题兜底写死旧品牌色 `#4cc2ff` → 中性灰。
  - 验证：定向 62 例 OK；截图审计**首跑完整 38 张 exit 0**（4 个此前不可达对话框首次入库）；`health_check` v9.24.0 产物 started_ok/smoke 1803ms。
  - 计划文档：`docs/plans` 三份按 plan-doc-audit 归档至 `docs/archive/plans/20261126/`；`计划书/UIUX与前端架构审查计划-20261126.md` 的 B1–B3 执行完毕，B4/B5 待产品决策。
  - 发布：commit `dc9ad12` · tag `v9.24.1` · Release 双资产上传且服务端 sha256 复验一致（`https://github.com/lza6/Git-clone-Max/releases/tag/v9.24.1`）；放行快集 2444 例 0 失败 / 覆盖率 81%（`evidence/rev22-release-gate.json`）。

- **2026-11-26 · v9.24.2（CI 红修复批）**
  - 内容：`path_guard` macOS 符号链接顶层目录缺口（`/etc`、`/tmp`、`/var` → `/private/*`）+ `bump` 守卫 `docs/plans/` 前缀豁免；随后独立审查整改（空守卫重写为 POSIX-only + 选择性 resolve + 精确断言；design-system 措辞勘误；known-issues 三条登记）。
  - CI：`45701084407`（修复推送）三平台绿；`45705622275`（审查整改后 HEAD `49d6287`）七 job 全绿。
  - 发布：commit `602eebc` · tag `v9.24.2` · Release 双资产 sha256（`c292798c…`）复验一致（`https://github.com/lza6/Git-clone-Max/releases/tag/v9.24.2`）；本地全量 discover 2574 例 2573 绿（1 例为打包并发伪失败，串行复跑 OK）；health started_ok smoke 2306ms（`evidence/rev22-release-9242.json`）。

- **2026-11-26 · Rev22 发布后补审计两轮 + 挂机收菜修复**
  - 第一轮（commit `efc4155`）：HEAD 全闸门复验（快集 2447 / 截图 38 / DRIFT 0）；计划文档 4 份保留零删除；开放项仍为 beads `13k`/`cuz` + B4/B5。
  - 第二轮（commit `0e9f148`，CI `45721180075` 三平台绿）：修 2 个发布后真问题——线程 hook 违背 CPython 语义误记 SystemExit；`exc_dump`「Qt 消息归档」文档谎 → 注入式 `install_qt_message_handler`（qFatal 遗言在 abort 前落盘）。终态快集 **2451 例 0 失败 / 81%**；GUI 启动冒烟 `MAIN_RC=0`（qt[WARN] 真实落盘）。`changelog.d/` 4 条碎片待下个版本聚合。
  - 外部扫描第二轮：Q1 落地；S1 SignPath → beads `q0j`、R1 Immutable Releases → `b1j`、L1 app.log 字段 → `7bo`。

## 2026-W49（2026-11-30 ~ 2026-12-06）

- **2026-11-30 · Rev23：计划书 B4/B5 收官 + v9.25.0 发布**
  - 内容：B4 启动组 9 复选框两列等宽网格（否决「四项一行」，G74 实测 1024 裁切；D49）；B5 工具菜单「过滤进度…」复用 progress_filter，折叠态可用（D50）；6 条 changelog 碎片聚合（含 Rev22 收菜轮 4 条）。
  - 验证：快集 2458（收口前；shipped 2459，绿证 CI 46346805490）/ coverage 81% / 慢集 exit 0 / 截图 40 张 exit 0 / health smoke 2305ms / CLI 契约 exit 2 / bench over_budget 0。
  - 发布：commit `fe28176` → tag `v9.25.0` → Release（服务端 + 独立下载 sha 双验；下载 exe 启动 smoke 4842ms 落盘）；回填 `0c70a26`、审计 `b9e3fab`；CI run 46346805490 / 46348486887 / 46353734793 全绿。
  - 计划文档：`计划书/UIUX与前端架构审查计划-20261126.md` B1–B5 全闭环 → 归档 `docs/archive/plans/20261130/` 后删除；尼尔森设计规范保留原地。
  - 审计：发布证据链复审（reviewer）2 Required + 3 建议全收口；`rules.md` §3 新增「数字必须可回源、复验必须落盘」；backlog `docs/plans/agent-backlog-20261130.md`（9 条一手文档来源，Top3 = core.longpaths / faulthandler / MCP 2026-07-28）。
  - **计划文档闭环审计第二轮**（doc-auditor 子代理独立审计 + 主控复核）：4 份候选文档全保留、可安全删除清单为空；3 处真实缺陷收口（审计快照 Rev7 引用更正 20261104→20261103、真机清单 prune 步骤改 CLI 口径、known-issues #9 过期尾注清除）；F5/B.2 两个 P3 登记入 known-issues；beads 新增 `3lu`（全项目逐行审计需用户决策）。尼尔森规范升格入库 `docs/usability-guidelines.md`：R5-5 预检↔镜像互斥说明实装（tooltip + zh/en 字典 + changelog 碎片）、U-2/U-3/U-16 缺口索引闭环、基线刷新 9.25.0。记录 `docs/计划文档审计-2026-11-30.md`；HTML 报告 §9 + 测验 12/12。

## 2026-W50（2026-12-07 ~ 2026-12-13）

- **2026-12-11 · 仅文档交付：UI 跨分辨率/性能/设计系统计划指南**
  - 产出：`计划书/UI-跨分辨率性能与设计系统计划指南-20261211.md`（模板→桌面映射表、断点/DPI/触摸/键盘策略、性能目标与「先测后改」触发条件、设计系统两条增量（auto 主题对比度 C2、间距收敛）、UX 缺口（U-15 忙态、NVDA 真人项）、P0–P3 分阶段卡、发布核对清单、12 条集成常见坑）。
  - 过时核查：根 `计划书/` 与「参考的结果计划指南」均已全闭环归档（20261130 / 20261201 manifest），无旧文件可更新，本文件为全新计划；文中引用的 16 个现存路径逐个核对存在，1 个测试为计划新增（拟名）。
  - 验证：`doc_drift_check.py` DRIFT 0；`test_g67_docs_freshness` + `test_g79_repo_hygiene` 共 22 例 OK。
  - 未执行（按计划模式）：`tests/test_rev25_layout_matrix.py` 等 P0/P1 代码改动与三项性能基线采集；均写成待执行卡。

- **2026-12-11 · Rev25 执行（v9.27.0）：计划落地 + 忙态/主题/基准**
  - 实现：DS-1 auto 主题响应系统高对比（`resolve_theme_name` 单点 + 激活重查；PyQt6 6.11 未绑定 `contrastPreferenceChanged`）；RESP-1 四档位×三页签几何矩阵守卫；U-15 余量接线四处（镜像测速/网络诊断/环境自检/诊断包对话框导出）；新增 `scripts/bench_result_flush.py`（500 条结果回灌 p95 12.2ms / over_100ms 0，P2 触发条件未满足不优化）。
  - 范围收口：四条同步重操作（文件校验/数据目录迁移/立即清理历史/导入元数据）不接忙态（同步阻塞前无法重绘），登记 `known-issues.md` Rev25；批次收尾 prune 254ms/10 万行保持 ADR-001 单写者现状。
  - 验证：ruff 0 / mypy 162 files Success / DRIFT 0 / 快集 **2514 · 0F · 0E · skip6 · 82%** / 全量 discover **2643 OK (skip4)** / 截图 40 张 exit 0 / CLI 契约 exit 2 / E2E PASS / health 热启动 1804ms；证据 `evidence/rev25-*`、`docs/验证记录-20261211.md`。
  - 版本：3 条 changelog 碎片聚合 → 9.27.0（15 载体）；PyInstaller 重建 → 便携 zip → winget 清单按新产物重生成（sha abe6a33a…）。
  - 独立审查：reviewer 首轮 **Request Changes** —— P1 测试依赖宿主机深浅色（非 Windows/offscreen 三平台 CI 必红）、P2 布局高度阈值字体回退风险、若干 P3（known-issues 措辞、架构行数贴容差、写而不读标志、未来枚举预留分支、docstring 误导）→ 全部收口：测试注入全部探测输入并断言精确值、阈值降 30/26、边界登记、行数改实测；最终快集 **2514 · 0F · 0E · skip6 · 82%**。
  - 发布：commit `45c6b7f` → tag `v9.27.0` → push（main push CI `48722817858` success：e2e/fast/slow/perf + 三平台 test 全绿）→ Release 已发（上架 exe 43,943,515B / zip 84,222,255B；body sha `abe6a33a…`/`3ddc2110…`）→ 独立下载 sha 一致 + 下载 exe 冒烟 `started_ok=true smoke 2805ms`。上传两轮先遇代理链路 408/900s 超时，改 `curl --noproxy '*'` 直连 201 成功（待办：发布脚本直达兜底）。

- **2026-12-11 · Rev25.1 处刑修复（9.27.1）：四轨补齐 + 5vj 高危项**
  - 修复：FTS 首启降级（v0/v6）、keyring 按字段分槽、三 mixin write_txn + `in_transaction` 语义、发布上传直连兜底、1280×800 结果行 3→9（折叠阈值计入快捷填充行）、截图夹具稳定并重定 40 张基线。
  - 四轨：UI 真点击 17 项 PASS；真实调用 CLI/MCP/HTTP-SSE + MCP 三跳 PASS；dist exe 真克隆/二次更新/真下载 15.6MB MSI 签名/GUI 真窗口 START-EXIT PASS；四域复审本地 claude -p 运行中。
  - 门禁：快集 2525/0F/0E/skip6/82%；全量 2654 OK(skip4) 618s；health 9.27.1 smoke 3324ms；像素 verify 0。
  - 复审闭环（两域，独立模型）：UI 域首轮「不通过」（默认 1240×840 仅 3 行、截图终态行有进度条、守卫缺样本、注释失实）→ 120px 余量改无条件、守卫补 (1240,840)/(1440,900)、删进度覆写；核心域 CONDITIONAL PASS（R1 兜底后再走坏代理、R2 提交权越界、R3 v9 失败零覆盖、R4 旧 keyring 槽 proxy 误当 token）→ 全部修复，修复轮复审判 **PASS**。另收窄 FTS 降级判据、删零调用 `_decrypt_or_keep`。
  - 终轮：快集 **2529 · 0F · 0E · skip6 · 81%**（`evidence/rev251-fast5.log`）；全量 discover **2658 OK (skip4)** 591s（`evidence/rev251-discover2.log`）；ruff/mypy/DRIFT/i18n 全绿。
  - 发布：commit `0d21097` → tag `v9.27.1` → push → Release id `478324428`（exe 43,957,751B / zip 84,246,077B；服务端 digest 与本地 sha 一致）→ 独立断点续传下载 exe sha 一致，下载产物 smoke 1803ms（`evidence/v9271-health-release.json`）。

- **2026-12-16 · Rev26 终局交付（9.27.2）：预算贯穿 + Git 状态恢复 + 校验异步 + tag 触达打包 + 审计资产收口**
  - 交付：单仓时间预算单调 deadline 贯穿 clone/更新/降级链并归 `CAT_BUDGET`；`_repository_state` 五态（探测失败判 `unknown` 不碰目录）；裸仓/工作树按真实形态路由；下载文件校验后台线程（64MB 后台哈希 GUI 最大停顿 14.3ms）；CI `push.tags v*` 仅跑 `packaging`。
  - 门禁与验收：快集 **2536 · 0F · 0E · skip6 · 81%**（`evidence/rev26-fast-r2.log`）；ruff 0 / mypy 162 Success / DRIFT 0 / I18N OK；UI 真点击 25/25、CLI 矩阵 8/8、dist exe E2E 11/11、截图 40 张 verify exit 0；四域独立复审最终全 PASS（`evidence/code-review-rev26-*.md`、`acceptance-rev26.json`）。
  - 发布：commit `f3124f8` → tag `v9.27.2` → Release id `484624694`（exe 43,993,253B / zip 84,303,856B）；独立直连下载双资产 sha256 与 API digest 一致，下载 exe smoke 2305ms（`evidence/rev26-download-verify.json`、`v9272-health-release.json`）。
  - 发布后 CI 修复：`2d84c27`（winget 清单 UTF-8 + 半截 JSON 反证容忍）、`38e87ef`/`2fbabcf`（ci_run_fast 槽异常钩子 + `QT_FORCE_STDERR_LOGGING=1`）→ main run 49802847958 全绿；`bbb9b97` 文档回填 → 49806736830 全绿。tag run 49776126199 红在打印中文 cp1252（发布后不可移动，记录 known-issues）。
  - 终局审计：补 workflow_status/memory/技能坑 11–14、`reports/change-report-20261216-rev26.html` + `evidence/rev26-quiz.json`（10/10）、`docs/plans/agent-backlog-20261216.md`；`5f853c1` CI 最小权限 + checkout 不留凭据 + job 超时；`3d817c8` 快集逐用例 id 追踪；`051f602` 补记。main 终态 run 49814105071（`1805873`）与 49828638777（`3d817c8`，macos 经 rerun）全绿。

## 2026-W51（2026-12-14 ~ 2026-12-20）

- **2026-12-17 · Rev27 交付（v9.27.3）：C6 更新校验按资产 digest + 发布闭环**
  - 交付（beads `268` closed）：更新检查收集最新 Release 每个资产的 API digest（`sha256:<hex>` 去前缀；null 回退 body 同扩展名行）；「校验我下载的文件」按所选文件：同名（大小写不敏感）→ 同扩展名（兼容 `foo (1).zip`）→ body 首个 sha 兜底；`check_latest_with_sha(..., digests_out=)` 保持五元组，`check_now`/`on_checked` 接线，`verify_downloaded_file` 基线 = `_last_release_sha` 或 `_last_release_digests`。
  - 活数据复现：真实 v9.27.2 zip（sha `4fbcb644…`）旧逻辑预期 body 首个 sha（exe）→ mismatch；新逻辑按资产名取 digest → match（`evidence/rev27-c6-realdata.json`）。
  - 门禁与验收：定向 113 OK / 守卫 215 OK skip1 / 快集 **2555 · 0F · 0E · skip6 · 81%**；ruff 0 / mypy 162 Success / DRIFT 0；UI 真点击 25/25、dist exe E2E 11/11、真调用 MCP 握手 9.27.3 + quickstart 3 OK、本地 health smoke 1803ms；独立审查 7 条（1 major + 6 minor）全部修复（补 fetcher=None 生产路径与 check_now 接线两例 + 同名优先级夹具 + 文档计数/证据脱敏）。
  - 发布：commit `9eaad14` → main CI run 49912372989 success（三平台一次过）→ tag `v9.27.3` CI run 49914759920 success（tag 打包首次全绿）→ Release id 485518023（exe 44,004,469B / zip 84,322,477B）；独立 `gh release download` 双资产 sha256 与 API digest 一致，下载 exe smoke 1802ms。
  - 聚合碎片 4 条：winget UTF-8、反证对照半截 JSON、`select_tests` cp1252、Windows 第二个 `--serve` 重复绑定 + C6；`tests/test_themes.py` 定时器隔离（`3lm` 仍 open）。
