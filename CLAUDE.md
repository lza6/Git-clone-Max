# CLAUDE.md — Git-clone-Max 项目约定（供 AI agent / 新协作者先读）

> 本文件是**项目级**约定。与全局 `~/.claude/CLAUDE.md` 冲突时，**项目级优先**（安全/授权边界除外）。
> 若发现本文件与代码不符：**以代码为准**，并顺手修正本文件（过期文档比没有文档更贵）。

---

## 0. 30 秒建立上下文

- **这是什么**：GitHub / GitLab / Gitee / Codeberg / Bitbucket / 自建主机的**批量并行克隆 + 增量更新 + 入库追踪**桌面工具（Python 3.10+ / PyQt6）。目标用户是"挂着刷几百个仓库"的个人开发者与小白用户。
- **入口**：`gcm/__main__.py`（GUI）· `gcm/cli.py`（`--cli [--json] [--diag] [--serve]`）· `gcm/mcp_server.py`（MCP stdio）· `gcm/http_api.py`（本地只读 HTTP）。
- **版本单源**：`gcm/__init__.py` 的 `__version__`。**任何其他地方出现版本号字面量都是 bug**（见 §5 守卫）。

**开工前必读（`.agent/`）：**

| 想知道什么 | 读哪个 |
|-----------|--------|
| 哪些验证已经跑过（别重复跑） | `.agent/memory/tested-scope.md` |
| 已知边界 / 未闭环（别当 bug 修） | `.agent/memory/known-issues.md` |
| 为什么这样设计（别推翻后重犯） | `.agent/memory/decisions.md` |
| 改这块有哪些连带影响 | `.agent/memory/change-index.md` |
| 做事流程（加功能/加 API/发版/回滚/审查/审计/计划文档清理） | `.agent/skills/README.md` |
| 计划文档审计结论与归档 | `docs/archive/plans/<日期>/archive-manifest.md` |
| AI 协作铁律（验收、反假闭环） | `.agent/rules.md` |

**权威文档的位置（避免读一堆过期文档）**：

| 想知道什么 | 读哪个（唯一事实源） |
|-----------|---------------------|
| 我该改哪、改动影响什么 | `docs/architecture.md` + `docs/adr/ADR-001..004` |
| 什么条件下允许宣称「完成」 | `policy.md`（交付门禁 / 任务分级 / 证据标签 / 停止条件） |
| 这条链路哪个测试证明它通 / 哪个接缝没覆盖 | `test_ledger.md`（S01–S40 接缝注册表 + 测试状态） |
| 某个节点本轮的真实命令与输出 | `evidence/<节点ID>.json` |
| 可复用的代码范式 | `docs/code-gems.md`（单写者/原子写/redact/批聚合/流控/注入时钟/契约/纯校验） |
| 设计 token / 色板 / 排版 / 组件规则 | `docs/design-system.md`（Rev15 起唯一活文档） |
| UI 可用性规则（十原则 R 编号 / 缺口索引 / 术语表） | `docs/usability-guidelines.md`（2026-11-30 升格） |
| agent 接入契约（CLI/MCP/HTTP schema、退出码、打码规则） | `docs/agent-contract.md` |
| 数据模型 / 迁移链 / 跨进程锁 | `docs/data-model.md` |
| 历次验证证据与审计报告 | `docs/验证记录-*.md` + `docs/reports/` |
| 每个版本交付了什么 | `from gcm import __changelog__`（定义在 `gcm/_changelog_data.py`，逐版本一条） |
| 还没做的（已知边界/技术债） | 本文件 §6 + 代码里的 `G##` 注释 |
| 跑过哪些验证、改哪块必跑哪些测试 | `docs/验证记录-*.md`（**改前先看，避免重复跑同一批验证**） |
| 慢测定位与提速 | `docs/慢测定位.md` |
| 当前迭代计划（草稿，执行完按 `plan-doc-audit.md` 归档） | `docs/plans/` |
| 发布流程 | `docs/RELEASE_CHECKLIST.md` |
| 产品定位与增长 | `docs/product-brief.md` |
| 并发/可观测边界 | `docs/perf-observability.md` |
| 交接与维护 SOP | `docs/SOP-交付与维护.md` |

---

## 1. 常用命令（Windows / bash；解释器一律用 `.venv/Scripts/python.exe`）

```bash
# 运行
./.venv/Scripts/python.exe -m gcm                          # GUI
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m gcm --cli --json urls.txt

# 测试（快集 ≈8.8min；慢集 ≈6min；全量 ≈15min）
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_g66_patch -v
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m coverage run --source=gcm scripts/ci_run_fast.py
./.venv/Scripts/python.exe -m coverage report --include="gcm/*"

# 质量闸（CI 同款）
./.venv/Scripts/python.exe -m ruff check gcm        # 必须 0 error（注意：CI 只查 gcm，不含 tests/scripts）
./.venv/Scripts/python.exe -m mypy gcm              # 必须 Success

# 打包 / 发布
./.venv/Scripts/python.exe -m PyInstaller --noconfirm Git-clone-Max.spec
./.venv/Scripts/python.exe scripts/publish_release.py --dry-run
```

> **Windows bash 陷阱**：本机无 `rg`/`find` 的 PATH，用 `grep -rn` 或 `python`。中文输出乱码时加 `PYTHONIOENCODING=utf-8`。

---

## 2. 目录职责（放文件前先确认）

```
gcm/app/     纯逻辑：引擎/URL 解析/诊断/告警/通知/看门狗/限流/探测（不 import Qt Widgets 以外的 UI）
gcm/db/      持久化：repo_db / settings / lists / history / runtime_sessions / progress_gc / progress_file
gcm/git/     git 子进程封装：service.py（同步）、archive.py（归档）
gcm/ui/      PyQt6 界面：main_window 及其拆分面板；**新 UI 逻辑优先独立模块**，别再塞 main_window.py
gcm/util/    跨层工具：redact（脱敏）/ filelock（跨进程文件锁）
gcm/i18n/    文案字典 zh/en（key 即中文，缺失回退中文）
skills/      agent 技能包（SKILL.md + scripts/），每个必须自包含验收步骤
scripts/     运维/CI/基准脚本（不参与打包）
tests/       测试（243 文件）；**新增测试文件默认落在 CI 快集**（scripts/ci_run_fast.py 用黑名单，不是白名单）。G80 起新增 `test_g80_contract` / `test_g80_hygiene` 两个守卫，改契约或删符号前先看它们。
docs/reports/ 历次审计报告（HTML，只读快照）
docs/        工程/产品/契约文档
```

---

## 3. 代码约定（本项目既有风格，请跟随，不要引入新范式）

- **子进程**：`subprocess.run(..., text=True)` **必须**同时给 `encoding`，但**不能无脑写 `"utf-8"`**：
  - **git** 输出 UTF-8 → 用 `encoding="utf-8", errors="replace"`。
  - **Windows 自带控制台工具（`schtasks` 等）** 输出 ANSI 代码页（中文系统 = GBK/cp936）
    → 用 `gcm/app/autostart.py:_console_encoding()`（取 `locale.getpreferredencoding(False)`，
    回退 `mbcs`）。写死 utf-8 会把用户可见的中文提示变成乱码（实测过的回归，别再犯）。
  - 通用判据：**先确认这个工具输出什么编码，再决定**。省略 `encoding` 则用系统 locale，
    对 UTF-8 输出的 git 会抛 `UnicodeDecodeError` 且 `stdout` 塌陷成 `None` →
    下游报「明明成功却失败」。此条有 AST 守卫强制（只强制「必须有 encoding」，不强制具体值）。
- **脱敏**：任何面向 UI / 日志 / agent 输出的文本，出站前过 `gcm/util/redact.redact`。
  `token` / `host_tokens` / `ssh_key` / URL 内嵌凭据一律打码。
- **SQL**：只允许参数化查询；`f-string` 只能用于 PRAGMA 常量（现状已如此）。DB 写入单线程 + `BEGIN IMMEDIATE` + `busy_timeout=30000`。
- **异常**：不要裸 `except:`；`except Exception` 必须要么记日志要么给出可操作提示，**禁止静默吞**（`# noqa: BLE001` 需附理由注释）。
  B 批（2026-11-26）新增 instance_bus / path_guard / startup_recovery / catalog 等恢复与防呆模块，
  except 预算 797→823→826（Rev25.1 +3：线程启动失败恢复分支）一次性登记（恢复路径不允许抛；pass-only 未涨，静默清理已重构为 `contextlib.suppress`；审查修正 +5：唤醒监听单连接兜底、编目只读回退、失败队列登记兜底、编目导出友好错误、last_run_at 双精度解析）。此后该预算只降不升。
- **资源**：文件/DB 连接/QThread/子进程都要有确定释放路径；Qt 对象注意父对象与线程亲和性。
- **不可变优先**：优先返回新对象而非就地改传入结构。
- **测试隔离铁律**：任何直接构造 `MainWindow`/`QWidget` 的测试，模块级先 `QApplication.instance() or QApplication([])`。
- **测试断言**：禁止绝对日期表达相对语义（`"2026-09-01"` + "距今 8 天" = 时间炸弹）。用 `datetime.now() - timedelta(...)`。
- **i18n**：用户可见新文案走 `tr()`；新增 key 必须同时进 `gcm/i18n/zh.py` 与 `en.py`。
- **事件/观测**：长流程或状态变化（排队/开始/进度/结果/重试）发布到
  `app/event_bus.EventBus`；发布**永不阻塞、永不抛**，负载在入总线前打码。
  不要把 SSE/诊断专用字段塞进 UI 信号（两者消费同一份事件）。
- **JSON 持久化**：一律走 `util/atomic_io.write_json_atomic` / `write_text_atomic`
  （唯一 tmp + flush/fsync + 替换退避）；不要自拼 `*.json.tmp`（并发会互相截断）。
- **文件规模**：新模块目标 200–400 行，硬上限 800 行；函数上限 50 行；嵌套上限 4 层。
- **Windows 约束**：不新增 `.sh`（用 PowerShell / node / python）；`.bat` 必须 CRLF（`.gitattributes` 已强制）。

---

## 4. 加一个新功能 / 新 API 的标准流程

1. **先读**：`docs/architecture.md` → 目标区域的 ADR → `docs/验证记录-*.md`（这块最近改过吗、必跑哪些测试）。
2. **判过期**：文档与代码冲突时以代码为准，**顺手修文档**（同一次提交里）。
3. **定点**：新能力落在哪一层（见 §2）？跨层调用是否已有现成契约（`docs/code-gems.md` 的范式可复用）？
4. **TDD**：先写失败测试（RED）→ 最小实现（GREEN）→ 重构（IMPROVE）。业务逻辑真跑，只对**外部边界**（网络/时钟/对话框/子进程）mock。
5. **加守卫**：如果这个 bug 属于"能再犯"的类型（版本漂移 / 编码 / 时间 / 安全边界），**补一个静态或 E2E 守卫测试**，别只修当下这一处。
6. **登记**：在 `changelog.d/` 下新建一条碎片（`python scripts/changelog.py new --category fixed --slug <短名> --title "<一句话能力>" --verify "<跑了什么>"`）。**不要再往 `gcm/__init__.py` 里加 changelog** —— 那里只放版本契约，回涨会被 `tests/test_g81_changelog` 拦下；
   新能力的「凭什么算完成」写进 `docs/验证记录-<日期>.md`（命令 + 真实输出摘要）。
7. **同步文档**：README 功能表 / `docs/agent-contract.md`（若涉及 agent 入口）/ `docs/architecture.md`（若涉及分层）/ 本文件（若涉及约定）。
8. **收尾**：`ruff check gcm` + `mypy gcm` + 定向回归 → 必要时快集 → 版本 bump（`__version__`）→ `python scripts/changelog.py build --version <X.Y.Z>`（碎片聚合）→ 打包 → 按 `docs/RELEASE_CHECKLIST.md` 发布。
9. **agent 可调用**：新能力若要暴露给 agent，同步更新 `skills/` 与 `docs/agent-contract.md`，并保证退出码语义（0/1/2，MCP 未启用为 3）与 `--json` schema 不被破坏。

---

## 5. 不可违反的红线（都有测试守卫，破坏了 CI 会红）

| 红线 | 守卫 |
|------|------|
| 版本号只能来自 `gcm.__version__`（含 pyproject / installer.iss / spec / changelog） | `tests/test_g66_patch.py::TestContractVersionSingleSource` + `TestPackagingVersionSync` |
| `subprocess` 文本模式必须显式给 `encoding`（gcm / scripts / tests 全覆盖）；git 用 utf-8，Windows 控制台工具用 `_console_encoding()` | `tests/test_g66_patch.py::TestSubprocessTextDecoding` + `TestSubprocessDecodeE2E` + `TestConsoleToolEncoding` |
| 测试不得用绝对日期表达相对语义 | `tests/test_g66_patch.py::TestNoTimeBombAssertions` |
| 本地 HTTP API 只允许回环绑定（服务无鉴权） | `tests/test_g66_patch.py::TestHttpApiBindHardening` |
| SSE 事件流同样只允许回环；事件在入总线前必须 `redact()`（URL 凭据/Authorization/token 参数） | `tests/test_g71_event_stream.py::TestSseEndpoint` · `TestEventBus::test_redaction_at_publish_boundary` |
| 错误「是否可自动重试」只能由 `app/errors.classify_error` 判定（429/5xx 可重试；401/403/404/磁盘满/平台限制不可） | `tests/test_g71_event_stream.py::TestErrorModel` · `TestRetryQueueVisibility` |
| JSON 原子写必须唯一 tmp + fsync；不得回退到固定 `.json.tmp` | `tests/test_g71_event_stream.py::TestAtomicWrites` |
| 诊断包只含已打码文本，不得打包 `settings.json`/数据库/仓库内容 | `tests/test_g71_event_stream.py::TestDiagBundle` |
| MCP / HTTP API **默认只读**，写操作需显式放行（`GCM_MCP_ENABLE=1` + `--allow-export` / `--allow-mutate`） | `tests/test_g56_mcp*.py` / `test_g56_api_write.py` |
| 付费外部 API 默认不真实调用（图像/视频/支付等）；用 mock 覆盖 success/timeout/rate_limit/malformed/retry_exhausted | 全局规则 + 现有 mock 惯例 |
| 写盘互斥必须**跨进程**：`settings.json` / `progress.json` 的读-改-写要走 `gcm/util/filelock.cross_process_lock`（线程锁只保护单进程，多实例会丢更新） | `tests/test_g67_closure.py::TestCrossProcessLock`（含无锁对照组反向自检） |
| 数据目录解析**唯一来源**是 `gcm.__main__.get_data_dir()`，任何模块不得自行拼 `<exe>/data` 或 `<源码>/data`（否则安装版读不到 `%APPDATA%` 里的配置） | `tests/test_g67_closure.py::TestExtraHostsUsesRealDataDir` |
| 同步网络 I/O（检查更新、诊断、归档、通知）**不得在 GUI 线程**执行：worker 只 `emit`，槽回主线程 | `tests/test_g66_patch.py::TestNoCrossThreadWidgetAccess` / `TestUpdateCheckThreading` |
| 自动重投（retry）必须复用上一批的 `host_by_key` / `fetch_depth` / `mirror`（否则污染 `host` 列、克隆语义错位） | `tests/test_g67_closure.py::TestRetryReusesBatchContext` |
| 新增的模块/函数/设置项**必须有生产调用点或 UI 入口**（只在 tests 里出现 = 虚伪实现） | `tests/test_g69_regressions.py::TestG69_18WiringClosure` |
| **三条边界冻结**：`gcm/app` 不再新增 Qt 依赖（现存 5 个文件白名单）；`["git"` 子进程不得在 `gcm/git/` 之外新增；SQL 只能在 `gcm/db/`（`reports.py` 为已登记例外） | `tests/test_g80_boundaries.py`（G80-B6） |
| 新增设置项必须**写入侧与消费侧都接线**（只写不读 = 用户改了没用） | 同上 |
| 断言 `GIT_CONFIG_*` 精确索引的测试必须隔离进程环境（父进程可能已带该变量） | `tests/_gitcfg_isolation.py` mixin |
| 异常处理分支不得引用不存在的 API（会把可容忍坏输入升级为全局中断） | `TestG69_18VerifierFindings::test_env_uses_only_existing_applog_api` |
| 绝不为了绿灯削弱断言、跳过测试、mock 生产逻辑 | 代码审查 |

---

## 6. 已知边界（诚实清单，别当 bug 修）

- **`计划书/` 台账已删，但「全部闭环」的说法不成立（G69-18 独立复验）**。
  该目录在提交 `e6a8759`（2026-10-14）被删，理由写的是「台账全部闭环并经用户确认」。
  2026-10-16 的独立复验推翻了它：**定时报表整条链路零生产调用点**、**阈值告警未接
  `on_alerts`**、**9 个设置字段只读不写**（用户够不到）—— 均已在本轮接线；
  但仍有未闭环项，见下方「未闭环（需立项）」。**不要再以「台账已删」当作已完成的证据。**
  2026-10-17 已完成**计划文档二次审计**：目录墓碑归档至
  `docs/archive/plans/20261017/archive-manifest.md`（含逐条状态表），`计划书/` 目录已移除。
  **2026-10-25 更新（G80-B2 / 用户决策 U-3）**：该目录在 Rev5 计划期间**又出现了**（204KB / 2,198 行），
  本轮**再次归档并删除**，manifest 见 `docs/archive/plans/20261024/archive-manifest.md`。
  与上次不同，这次**不声称「全部闭环」**：删除依据是用户**明确放弃**了当时仍未闭环的 5 项
  —— `T-41`（`MainWindow.__init__` 233 行拆分）、`T-42`（`_launch` 129 行拆分）、
  `T-43`（`settings_groups.py` 783 行拆分）、`P2-5`（企业代理/中间人 TLS 下更新检查静默失败）、
  `P2-8`（根目录历史 `.log` 残留）。**这 5 项是「明确不做」，不是「已完成」**，别把删除当证据。
- **未闭环（需立项，勿当成已完成）**：
  - ~~`G54-4 引导清单`：台账标 ✅，实际全库无该组件。~~
    **2026-10-17 更正**：v9.4.3 已实现 `gcm/ui/checklist.py`（5 项，首启提示一次，
    设置页入口），守卫 `tests/test_g69_checklist.py`。
  - ~~`G53-1 health_card`：台账称新增 JSON 列 + 雷达图，实际仍是单值 `repo_health` + 派生视图。~~
    **2026-10-18 已闭环（v9.6.0）**：雷达图已落地（`gcm/ui/radar_chart.py`，统计中心挂载，
    6 维、三主题可读，守卫 `tests/test_g53_radar.py`）。**`health_card` 列刻意不加**：
    评分由 `sync_history` 实时派生（`alerts.scorecard_for_repo`）是唯一事实源，
    再存一份冗余列会漂移；若将来需要「历史评分趋势」，应新建快照表而不是加列。
  - ~~`G58-3 代理凭据`：台账称「解析 + 加密落盘」，实际未解析、`settings.proxy` 明文落盘。~~
    **2026-10-17 更正**：`SettingsStore.save()` 已对 `proxy` 调 `_encrypt_token`，加载时 `_decrypt_or_keep`
    （`gcm/db/settings.py:366,407-409`）。「解析」不是必需项 —— 代理以完整 URL 注入
    `http_proxy/https_proxy`，git 原生支持 `http://user:pass@host:port`（`git/service.py:492-494`）。
  - `G58-1 统一限流`：原「统一限流」模块在 v9.2.0 因**零生产调用点**被删除；
    git 侧限速由 `settings.rate_limit_kbps` → `http.lowSpeedLimit` 承担。
    「统一限流」当前**没有真实调用场景**，不属缺陷。
  - ~~`G58-2 镜像测速择优`：只有静态 `mirror_prefix`，未实现候选测速排序。~~
    **2026-10-18 已闭环（v9.5.0）**：`gcm/app/mirrors.py`（多候选 + 预设）+
    `gcm/app/mirror_probe.py`（`git ls-remote` 短超时探测 + 缓存）+
    克隆前探测择优、克隆失败回退源站、更新失败在镜像/源站间切换。
- **~~镜像默认启用（G58-2，v9.5.0）~~ → 已作废（v9.12.1）**：内置国内镜像**已永久移除**。
  实测（2026-11-01，同一仓库 `lza6/Git-clone-Max`，干净临时目录、各两轮）：
  走镜像 **24,836 / 24,398 ms** vs 直连 **3,079 / 2,971 ms** —— **慢约 8 倍**。
  而且每个仓库克隆前还要先 `git ls-remote` 探测一轮候选（每个最多 8s）。
  `DEFAULT_GITHUB_MIRRORS` 现为**空元组**，`mirror_use_presets` 字段保留但已失效；
  **用户自定义 `mirror_prefix` 仍支持**，「有凭据绝不走镜像」「失败回退源站」两条约束不变。
  守卫：`test_g58_mirror_failover.test_no_builtin_presets_at_all` + `test_default_settings_do_not_use_mirrors`。
  以下为历史说明（保留供考古，**不要再按它行事**）：内置 4 个国内 GitHub 镜像**默认开启**。
  三条边界必须守住：① 只对 `github.com` + HTTPS 生效；② **有令牌/主机凭据时绝不用镜像**
  （第三方镜像能看到 `Authorization` 头）；③ 源站永远是最后候选，镜像全挂也能继续。
  预设是 2026-10-18 用 `git ls-remote` 实测的第三方服务，会失效；设置页可关闭或
  用「测速并排序」按当前网络重排。**不要用 HTTP HEAD 判断镜像可用性** ——
  实测 HEAD 结果与 git 能否工作不一致（见 `gcm/app/mirror_probe.py` 顶部说明）。
- **镜像凭据边界（G69-21，v9.6.0 加固）**：认证头必须是 **URL 作用域**
  （`http.https://<host>/.extraHeader`），不能用全局 `http.extraHeader`
  （全局头会随 fetch 发给 origin 实际所在的主机）。镜像克隆成功后必须立即
  `remote set-url origin <源站>`，镜像只记在 `gcm.mirror`；旧仓库在更新时自动规范化。
  全局/系统 git 配置里带 `http.*extraHeader` 时**整体禁用镜像**；
  URL 内嵌凭据（`https://user:pass@host`）不参与镜像。
  - ~~`v9.1.3 ~ v9.3.2` 未打 git tag~~ **该条不成立，已于 2026-10-17 更正**：
    这些 tag **在远端一直存在**，是本地未 `git fetch --tags` 造成的误判。
    实测 `git ls-remote --tags origin` 后逐个校验：v9.x 全部 tag 与其提交的
    `__version__` **逐一对得上**。教训：**涉及远端状态的结论必须先 fetch 再下**。
- **CI `test` job 的原生崩溃（已根治，2026-10-24 G79b 复核更正）**：
  Linux/macOS 曾表现为 `exit 139`（SIGSEGV），本机 Windows 可复现。
  **历史根因**：`MainWindow` 等 Qt 控件由**引用环**维持 —— `del w` 之后不被引用计数回收，
  只有 `gc.collect()` 才回收（一次 369 个对象）。销毁时机于是落到 Python 的**自动循环 GC** 上，
  而它在**任意分配点**触发（包括 `QApplication.processEvents()` 内部）→ Qt 在事件分发中途
  销毁控件与子定时器 → `QTimerInfoList::activateTimers` 解引用已释放对象 → 崩溃。
  这解释了当时的全部观测：崩溃点随机漂移、`PYTHONMALLOC=debug` 会改变结果、测试越多越易崩。
  **现状（已闭环）**：引用环在 **9.4.2–9.4.5** 被真正打断（4 个 Panel 的 owner 改弱引用、
  信号连接不再用 `lambda` 捕获 `self`、回调/闭包全改弱引用，含 `show()` 路径）；
  运行器的 `gc.disable()` **已移除**（`scripts/ci_run_fast.py:134` 明写「不做任何 GC 特殊处理」，
  全库 `grep gc.disable` 仅命中历史注释）。守卫 `tests/test_g69_regressions.py::TestG69_18NoMainWindowRefCycle`
  实测 `del w` 后不调 `gc.collect()` 即按引用计数释放。
  **因此「改造 42 个测试文件加确定性收尾」已不是待办**（旧版本这份文档曾如此登记，属过期描述）。
  新增代码的约束仍然有效：**信号连接用绑定方法，不要 `lambda` 捕获 `self`**（会重新成环）；
  **不得**用 `skip`/重试把崩溃「弄绿」。
- **CI 已锁定 PyQt6 版本**：`.github/workflows/ci.yml` 在 **5 处** `pip install PyQt6==6.11.0`
  （G84 复核：此前文档写 4 处，实为 5 处 —— 这类"数一条命令出现几次"的断言也会漂，
  所以 `scripts/doc_drift_check.py` 现在锚的是**机制**：CI 必须读 `requirements-build.txt`，
  且不得硬编码 coverage/ruff/mypy 版本）。
- **ruff / mypy / coverage 的版本在 CI 上也是锁的**（G84 更正）：CI 的 Lint/Type 步骤
  与各 job 的依赖安装都走 `pip install -r requirements-build.txt`（`ruff==0.17.3`,
  `mypy==2.4.1`, `coverage==7.16.2`）。旧文档写的"裸装 ruff/mypy、CI 版本不锁"
  **已在 C1-12 修掉**，是过期描述；G84 又把 ci.yml 里残留的两行 `coverage==7.16.0`
  （会被下一行覆盖的冗余钉版）删了。别再照旧文档行事。
- **代码规模现状（2026-11-26 B 批实测，`python scripts/dev_metrics.py` 可一键复测）**：仍为 **6 个**文件超 800 行 —— `main_window.py` **3724**、
  `service.py` **2106**、`engine.py` **1865**、`gcm/i18n/zh.py` **1329**、`gcm/i18n/en.py` **1334**（后两个是**生成字典**，一行一条文案，拆分无意义，已在 `_ACCEPTED_OVERSIZED` 登记）、`progress_table.py` **808** 已越过并被登记（`repo_db.py` **791**、
  `settings_panel.py` **789**、`settings_groups.py` **800** 均在 800 线内；
  G76 新增 `settings_actions.py`（G84 后 326，设置页动作型回调）就是为了让这两个设置模块不越线；G77 把更新检查三段抽到 `update_flow.py`（205），主窗从 2750 降到 2658；G78 修 chip 裁切时 +7 行 → 2665；G79b 给紧凑布局补注释 +5 行 → 2670；G80 新增回调+后台任务接线后 2765；G82 A5-4 确认范式 +25 行 → 2790；上一版 C1 批 +1 行 → 2791；本版（X-4 布局修复）+3 行 → **2794**。**超 800 行集合现在有守卫**（`tests/test_g79_repo_hygiene::TestNoNewOversizedModules` 用集合相等断言），新增第 7 个超限文件会直接红。
  G75 把 `theme.py` 从 598 拆到 **347**（色板→`palettes`、字排→`typography`、QSS→`qss_build`），
  并把批次总览/结果文案/齿条/pill 各自成模块；
  **20 个**函数超 100 行（Rev17 T4 拆分后最大 `qss_build._build_qss` 262 行，`MainWindow.__init__` 已降至 187）。这两条数字（模块行数表 + 超长函数数）
  现已由 `scripts/doc_drift_check.py` 守住：改了代码没同步文档 → `DRIFT n` 非 0 退出。
  G71 已完成的长函数拆分：`service._update` **337→105**（拆出 `_update_bare_mirror` /
  `_fetch_remote` / `_merge_remote`）、`MainWindow._launch` **153→129**（参数映射拆到
  `ui/engine_factory.py`）、`_build_download_tab` **191→约 35**（控件搭建拆到
  `ui/download_layout.py`）。`build_settings_ui` 曾达 432 行，已拆为 `settings_groups.py`
  的 7 个构建器；G70 把进度 delegate 拆到 `progress_delegate.py`（65 行）。
  **这是已登记的、被显式接受的技术债，不是缺陷**：`main_window.py` 的体量在
  「拆分收益 < 回归风险」区间，一次大规模 UI 重排会危及发布稳定性。
  约束是**增量的**：新增 UI 逻辑一律落独立模块（既有 `failure_panel` / `onboarding` /
  `progress_table` / `progress_delegate` / `layout` / `settings_panel` / `retry_panel` /
  `engine_factory` / `download_layout` / `event_panel` 先例），不得再往 `main_window.py` 里塞。
  下次动这几块时**顺手**把所在函数拆小。
- **视觉系统分层（G75 起，勿回退）**：色值只放 `palettes`、字号/字族只放 `typography`、
  QSS 只在 `qss_build`、自绘形状在 `status_pill`、用户可见结果文案在 `result_labels`。
  `theme.py` 只做主题状态 + 兼容再导出（22 个符号，拆之前先看 `tests/test_g46_theme.py`）。
  三条硬规则：①**颜色只有一个来源** —— 自绘 delegate / 日志高亮 / 托盘图标都读
  `theme.current_palette()`，它必须已包含强调色预设（G75 实测过"QSS 一套旧蓝、行内进度条一套新青"的双真相）；
  ②**状态不得用字符符号**（✓ ✕ ⚠ ⊘ 在微软雅黑缺字形 → tofu），用 `status_pill.draw_shape` 的几何图形，
  形状互不相同才算色盲可辨；③**默认主题不得退回 GitHub Primer 色**（`#0d1117`/`#58a6ff`），
  有守卫 `tests/test_g75_visual_system.TestAntiGenericAesthetics`。
- **字体只用系统内置**：Bahnschrift（显示/数字）、Microsoft YaHei UI（中文）、Cascadia Mono（数据/日志）。
  不打包 ttf、不联网下载；CI 在 Linux/macOS 上没有这些字族，字体**存在性**断言必须条件化
  （只断言 QSS 字族链，见 `tests/test_g75_visual_system.TestFontFamilies`）。
- **事件流是进程内、非持久**：`app/event_bus.py` 非进度事件环形缓冲默认 500 条、进度事件单独 200 条，
  进程退出即丢；需要跨重启审计请用 `app.log` / `notify.log` / `progress.json`。
  SSE 订阅者慢时**丢最旧事件**（`stats.dropped` 可观测），绝不阻塞克隆。
- **SSE 必须由 GUI 进程托管才看得到引擎事件**：设置页「本地 API / 事件流」
  （`local_api_enabled` / `local_api_port`）会在 GUI 进程内起 `GcmApiServer`；
  独立 `--serve` 进程与 GUI 是两个进程，事件总线不互通（只能看到自身事件）。
- **SSE 与其它 HTTP 端点同一边界**：只绑回环 + Host/Origin 校验，**无鉴权**；
  事件在入总线前已 `redact()`。不要把事件流经反向代理裸奔到公网。
- **重试判据唯一来源是 `app/errors.classify_error`**：UI 分类、重试队列、SSE
  `task_error` 必须共用它；新增错误文案时改这一处，不要再在 UI 里写关键字表。
- **app.log 落盘即打码（G72）**：`applog.RedactingFormatter` 在 Formatter 层对
  最终文本跑 `redact`（含高置信 token 前缀/Windows 路径变体）；新增日志出口不要
  绕过 `applog.info/warn/error`。
- **SSE 续传/背压（G72）**：优先 `Last-Event-ID`（seq 精确补发），`replay` 是兜底；
  并发订阅上限 16（超限 503）、写超时 30s、慢订阅者指标在
  `stats.subscribers_detail`。
- **重试退避带 jitter（G72）**：`delay = min(base*n, 1h)` 后 50%–100% 抖动；
  单次 tick 最多重投 50 条。测试精确时间时注入 `jitter=lambda d: d`。
- **覆盖率门禁是快集口径**（Windows 81 / POSIX 80），不是全量口径；POSIX 低 1 个点源于 `msvcrt`/`schtasks`/`winreg` 分支不可执行。
- **`gcm/ui/*.py` 有 E501 豁免**（纯中文文案长行，East-Asian 宽度计数）；`gcm/i18n/*.py` 为生成文件同样豁免；`gcm/db/settings.py` 也有 E501 豁免（字段注释长行）。
- **CI 只在 Linux 上跑慢集**：Windows 特有的编码/路径问题必须本机验证，别只信 CI 绿灯。
- **打包构建已进 CI（G80-B3，仅 tag / 手动触发）**：`.github/workflows/ci.yml` 的 `packaging` job 在
  windows-latest 上跑 `PyInstaller → build_portable_zip.py → health_check.py --json`，产物 JSON + zip 作为 artifact。
  **但它不进每次 push**（打包+冒烟 5~10 分钟，会拖垮反馈），所以「本地发版前必须自己跑一遍 health_check.py」这条不变；
  **CI 绿 ≠ 你手上这个 exe 能起来**（杀软/代理/路径差异是本项目历史最常见的假绿来源）。
- **技能包脚本用 `sys.executable` 找解释器**：在打包 exe 环境下需改为打包路径（见 `skills/G56-1-验收说明.md` 遗留风险）。
- **`report.export_xlsx` 依赖可选包 openpyxl**：缺失时抛带安装提示的 RuntimeError（不静默降级）。


<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:6cd5cc61 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/SYNC_CONCEPTS.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->
