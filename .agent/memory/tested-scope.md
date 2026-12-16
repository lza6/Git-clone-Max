---
topic: tested-scope
updated: 2026-12-17
owner: Verifier
---
# 已测试范围（tested-scope）

> **最新记录在文件末尾**：`## 2026-12-17 · 终局审计第二轮` 与 `## 2026-12-16 · Rev26 / v9.27.2`。
> 下方各节是历史运行记录（含早期重复的「最新」标题，已标为历史），勿当当前口径。

## 历史轮次（2026-11-30 · Rev23，基线 v9.25.0 发布轮）

| 项 | 命令 | 结果（实测） |
|---|---|---|
| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（161 源文件） |
| 文档漂移 / i18n | `doc_drift_check.py` / `i18n_coverage.py` | `DRIFT 0` / `I18N OK` |
| 定向回归 | rev23 守卫(8) + 设置页/菜单/Rev22/G76/G70 系(112) + 守卫三文件(60) | 全绿 |
| 快集 | `ci_run_fast.py` | **Ran 2458 · 0 失败 · 0 错误 · 6 skipped**（收口前口径；审查收口 +1 测试后，最终轮以 coverage 口径 exit 0 为准） |
| 覆盖率 | `coverage report --include="gcm/*"` | **TOTAL 81%**（门禁 Win 81，达线） |
| 慢集 | `unittest discover -s tests` | exit 0 全绿 |
| 契约 | CLI 无效输入 / 版本守卫 / winget | exit 2 + 结构化 JSON；版本守卫 11+9 例 OK；`--check` 与产物 sha 一致 |
| 产物 | `health_check.py --json evidence/v9250-health.json` | `started_ok=true` · smoke 2305ms · 9.25.0 sha 一致 |
| 视觉 | 截图审计 + `pixel_diff` | 40 张 exit 0；6 项差异逐条归因（B4 预期 2 / 新增 2 / 随机数据噪声 2） |
| 基准 | `bench_resize` / `bench_scale` | over_budget 0 · late_moves 0；3000 仓 list 14.88ms / prune@10万 238ms |
| CI | run 46346805490 / 46348486887 | 均 success（三平台 + slow + e2e + perf） |
| Release | publish + 独立下载复验 | 服务端与本地 sha 双重一致；下载 exe 真实启动 4842ms（证据 `evidence/v9250-health-release.json`） |

> 详细证据:`docs/验证记录-2026-11-30-Rev23.md` · `evidence/rev23-b4b5.json` · `evidence/v9250-health.json`。

## 历史：Rev22 终极审计轮（2026-11-26，基线 v9.24.0）

| 项 | 命令 | 结果（实测） |
|---|---|---|
| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（**161** 源文件） |
| 文档漂移 / i18n | `doc_drift_check.py` / `i18n_coverage.py` | `DRIFT 0` / `I18N OK` |
| 发布台账 | `changelog.py check` | 94 条历史 / 0 条待发布碎片（修复轮新增 4 条碎片） |
| 基线快集 | `coverage run --source=gcm scripts/ci_run_fast.py`（修复前） | 2438 例 · failures=1（winget 清单 sha 漂移）· skipped=5 · 覆盖率 81% |
| 产物健康 | `health_check.py --json`（v9.24.0 dist） | `started_ok=true` · smoke 1803ms · 版本/sha 一致 |
| 截图审计 | `ui_screenshot_audit.py`（离屏，修复后） | **38 张 · exit 0（历史首次）**：此前固定在 dialog_statistics 后 0xC0000409，后 4 个对话框从未被截到 |
| 定向回归 | `test_rev22_fixes` + g43_stats_slow + g37_stats + c6_sparkline + g78_quick_scroll + i18n_coverage + g79 + g67 | 62 例 OK |
| winget | `gen_winget_manifest.py --check` | exit 0（重生成后） |
| 统计对话框生命周期 | 临时最小复现脚本（wrapper 已删 → close → 周期切换） | exit 0（修复前：RuntimeError → abort） |

> **别再重复跑**：本轮口径覆盖质量闸/审计脚本/统计对话框/历史按钮。改 `statistics_dialog.py`
> 只须重跑 `test_rev22_fixes` + `test_g43_stats_slow`；改 ui 可见字符串重跑 `test_rev22_fixes` 字形守卫。

## 历史：Rev14 收尾轮（2026-11-06）

| 项 | 命令 | 结果（实测） |
|---|---|---|
| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（**140** 源文件） |
| 文档漂移 | `scripts/doc_drift_check.py` | `DRIFT 0` |
| i18n 棘轮 | `scripts/i18n_coverage.py` | `I18N OK`（未走 `tr()` 的中文字面量 1517 → **1418**） |
| 发布台账 | `scripts/changelog.py check` | 86 条历史 / 0 条待发布碎片（9.18.8 已聚合） |
| 全快集 | `scripts/ci_run_fast.py` | **2128 例 · failures=0 · errors=0 · skipped=4**（9.18.9 发布前终验） |
| exe 真启动 | `scripts/health_check.py --json` | `started_ok=true` · `repos_db_created=true`（9.18.8 3972ms / 9.18.9 7299ms） |
| i18n | `scripts/i18n_coverage.py` | **I18N OK**（未走 `tr()` 中文字面量 1517 → **1355**，排除发布说明口径 1269）；英文模式三页签可见中文 **0** |
| 小屏几何 | 自建探针（9 尺寸 × 3 字号） | 27 组合 + 900×480 **零裁切**（含「更多 ▸」） |
| 真实 GUI E2E | 离屏真窗口点「开始」（真网络） | 第1轮 `成功/新建克隆/克隆完成/2.1s`；第2轮 `已跳过/—/已完成，跳过` + 状态栏「跳过 1」 |
| DPI 矩阵 | `scripts/check_dpi_matrix.py` | 1.25/1.5/1.75/2.0 四档 `exit 0` · **0 裁切**（`evidence/rev14-dpi.json`） |
| 像素基线 | `pixel_diff.compare_dirs` | 基线 vs 同代码第二份 → **回归 0 / 缺失 0 / 新增 0** |
| 首帧位移 | `scripts/bench_resize.py` | `first_frame_moves=**31**`（目标 0，**未达成**：来源 show 后 150ms 的布局去抖重算） |

> **别再重复跑**：上面这批就是 Rev14 收尾轮的完整口径。改 `gcm/ui/` 布局或折叠阈值时
> 只需重跑 `test_ui_compact_visibility` + `test_rev13_adapt` + `test_g70_ui_upgrade`。


## 历史轮次（2026-11-03 · v9.17.0 G83 批）

| 项 | 命令 | 结果（实测） |
|---|---|---|
| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（**119** 源文件） |
| 新守卫三件套 | `vulture gcm --min-confidence 90` / `zero_assert_scan.py tests` / `memory_check.py` | **0 发现 / 0 零断言 / 0 问题**（首轮分别抓出 1 死参数、8 零断言测试、7 缺 frontmatter——全部已修） |
| 自适应间隔 | `tests.test_g83_adaptive_interval` + `test_g83_adaptive_wiring` | 13 用例全绿（纯函数 7 + 主窗接线 6） |
| 定向回归 | g79/g53/g75/g69/c1/c6/doc_drift/g374/g37/g81 | 全绿（修复了先前已存在的根目录白名单红灯） |
| 版本契约 | `test_g66_patch.TestPackagingVersionSync` + `TestContractVersionSingleSource` + `test_g81_changelog` | 20 用例 OK（9.17.0 六载体同步） |
| 变异自检 | 零断言守卫抓注入用例 / memory_check 抓坏 change-index 路径 | 两次 **MUTATION_OK** |
| 文档漂移 | `doc_drift_check.py` | **DRIFT 0** |
| 全量快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | 见 evidence/G83-batch.json（后台跑，完成后回填） |
| 打包 exe E2E | 未跑 | 发布时按 RELEASE_CHECKLIST 执行 |

**G83 教训**：
①自适应退避的纯函数 `next_interval_minutes` 里 `None`（无历史）与 `0`（有变更）
语义不同，`not streak` 会把两者合并——分别判。
② MainWindow 默认 `auto_update_minutes=0`（关），接线测试必须先显式开启，
否则 `_note_batch_change` 的提前 return 会让 streak 永远是 None。
③ ruff 的 `scripts/` 检查是本地宽口径（CI 只查 gcm）——引入新脚本时别
把 CI 范围外的存量 E501 当成自己的回归。

## 历史（2026-11-02 · v9.15.0 C3 收官 + C4 检索）

| 项 | 命令 | 结果（实测） |
|---|---|---|
| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（**114** 源文件） |
| 全量快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | **Ran 1806 · 0 失败 · 0 错误 · 4 skipped** |
| 覆盖率 | `coverage report --include="gcm/*"` | **82%**（门禁 Win 81 / POSIX 80；比上版低 1 点，因新增 5 个模块的防御分支） |
| 文档漂移（7 类）/ i18n | `doc_drift_check.py` / `i18n_coverage.py` | **DRIFT 0** / **I18N OK** |
| except / pass-only | AST 统计 | **667 / 282**（pass-only 未涨） |
| C3/C4 定向 | `tests.test_c3_data`（15）· `tests.test_c4_search`（24） | 全绿 |
| 打包 | PyInstaller → zip → health_check | exe 41,842,989 B · zip 80,583,107 B · **7/7 OK** |
| 打包 exe E2E | `dist/Git-clone-Max.exe --cli --json` | exit 0 · cloned · 直连 |
| CI 三平台 | 提交 `4ccf725` | **7/7 job success** |
| Release 复验 | `gh release download v9.15.0` + sha256 + 真跑 | 逐字节一致 · 下载版 exit 0 |

**本轮教训（勿重犯）**：
①**别把 schema 版本钉死在与它无关的用例里**（`test_g81_knowledge` / `test_c3_data` 各犯一次）——
应断言「等于 `_SCHEMA_VERSION` 且 ≥N」。
②**外部内容 FTS 表的 `count(*)` 不能用来判"索引是否存在"**（它从内容表读，永远等于 repos 行数）
→ `ensure_fts()` 直接对齐（重建成本毫秒级，调用点只有两个）。
③**活文档标题里不要写版本号**（`慢测定位.md` §7 因此撞了版本守卫）。
④**新搜索功能必须同时测「两字中文」**：这是 trigram 的硬下限，不测就等于没做。

---
> 下面是历史记录（v9.14.0 / v9.13.0 / v9.12.x / v9.11.0 及更早），保留供考古；数字以本文件顶部为准。

> 下面是历史记录（v9.13.0 / v9.12.1 / v9.12.0 / v9.11.0 及更早），保留供考古；数字以本文件顶部为准。

> 下面是历史记录（v9.12.1 / v9.12.0 / v9.11.0 及更早），保留供考古；数字以本文件顶部为准。

> 下面是历史记录（v9.12.0 / v9.11.0 及更早），保留供考古；数字以本文件顶部为准。

> 下面是历史记录（v9.11.0 G82 及更早），保留供考古；数字以本文件顶部为准。

| 质量闸 | `ruff check gcm` / `mypy gcm` | All checks passed / Success（**86 文件**） |
| 快集全量 | `coverage run --source=gcm scripts/ci_run_fast.py` | **Ran 1415 · failures=0 · errors=0 · skipped=4** |
| 覆盖率 | `coverage report --include="gcm/*"` | **TOTAL 82%**（门禁 Windows 81 / POSIX 80） |
| G76 新增守卫 | `unittest tests.test_g76_wiring` | Ran 23 · OK |
| 设置/进度/管理/更新定向 | 11 个模块合集 | Ran 234 · OK |
| 视觉系统 | `unittest tests.test_g75_visual_system` | Ran 43 · OK（skipped=1：字族存在性按平台条件化） |
| 源码级 git E2E | `scripts/e2e_smoke.py` | `E2E_SMOKE_RESULT: PASS`（clone/ff 拒绝/冲突/abort/HEAD） |
| 打包 E2E | `dist/Git-clone-Max-portable/Git-clone-Max.exe --cli --json urls.txt` | `action=cloned` → 二次 `action=fetched / 已是最新`，exit 0 |
| 性能基准 | `scripts/bench_g70_ui.py` | 500 行插入 26.82ms · delegate 0 子控件 · 启动 97.84ms · QSS 缓存 2.39→0.02ms |
| 截图审计 | `scripts/ui_screenshot_audit.py reports/ui-g75` | 38 PNG（基线 `reports/ui-baseline-983` 同为 38） |
| 构建 + 健康 | `PyInstaller` + `build_portable_zip.py` + `health_check.py` | exe 41,340,204 B · zip 79,756,248 B · version_match 9.9.0 · started_ok=true |
| 文档守卫 | `unittest tests.test_g67_docs_freshness` | Ran 11 · OK |

**本轮没跑（别当成已覆盖）**：本机 Windows 慢集、CI 三平台、真机 125% DPI 目检、
数据目录真实搬移（不可逆，自动化里只断言「拒绝在跑任务」与「调用既有实现」）。

## 1. 质量闸（每次改 `gcm/` 必跑，~30s）

```bash
./.venv/Scripts/python.exe -m ruff check gcm     # 必须 All checks passed
./.venv/Scripts/python.exe -m mypy gcm           # 必须 Success
```

| 时间 | ruff | mypy |
|------|------|------|
| 2026-10-17 | All checks passed | Success（66 文件） |

---

## 2. 快集全量（改 `gcm/` 或 `tests/` 必跑，~13min）

```bash
rm -f .coverage
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m coverage run --source=gcm scripts/ci_run_fast.py
./.venv/Scripts/python.exe -m coverage report --include="gcm/*"
```

| 时间 | 结果 |
|------|------|
| 2026-10-17 | `Ran 1122 · failures=0 errors=0 skipped=3 · 原生崩溃 0 · 覆盖 81%` |
| 2026-10-18 v9.5.0 | `Ran 1177 · failures=0 errors=0 skipped=3 · 原生崩溃 0 · 覆盖 82%`（镜像多备援后） |
| 2026-10-18 v9.4.7 | `Ran 1143 · failures=0 errors=0 skipped=3 · 原生崩溃 0 · 覆盖 82%` |
| 2026-10-17 v9.4.5 | 连跑 3 次：1115 / 1115 / 1122，0 崩溃（**已移除 GC 安全网**） |

---

## 3. 定向回归（改对应区域时跑，秒级~分钟级）

| 区域 | 命令 |
|------|------|
| 接线/生命周期/环境守卫 | `python -m unittest tests.test_g69_regressions` |
| Webhook 幂等/审计/重试 | `python -m unittest tests.test_g69_notify_hardening` |
| 引导清单 | `python -m unittest tests.test_g69_checklist` |
| **接线缺口（搜索/高亮/收藏/Star/告警配置）** | `python -m unittest tests.test_g69_wiring_gaps` |
| **镜像多备援/安全** | `python -m unittest tests.test_g58_mirror_failover`（43，含真实 git E2E） |
| **评分卡雷达图** | `python -m unittest tests.test_g53_radar`（9） |
| 版本单源 + 打包同步 + 文档新鲜度 | `python -m unittest tests.test_g66_patch.TestContractVersionSingleSource tests.test_g66_patch.TestPackagingVersionSync tests.test_g67_docs_freshness` |
| MCP / HTTP / CLI 契约 | `python -m unittest tests.test_g56_mcp tests.test_g56_mcp_extra tests.test_g56_contract tests.test_g56_cli_json tests.test_g56_api_extra tests.test_g56_api_write` |
| 凭据/环境隔离 | `python -m unittest tests.test_token tests.test_rate_limit tests.test_security_hardening` |
| 设置页控件契约 | `python -m unittest tests.test_g68_settings_ui` |

---

## 4. 干净检出对照（改数据目录 / 测试环境逻辑后必做）

本机有 `data/` 目录，干净检出没有 —— 这个差异会改变若干测试路径。

```bash
rm -rf /d/tmp/gcm_clean && mkdir -p /d/tmp/gcm_clean
git archive HEAD | tar -x -C /d/tmp/gcm_clean
cd /d/tmp/gcm_clean
QT_QPA_PLATFORM=offscreen "<项目>/.venv/Scripts/python.exe" -m coverage run --source=gcm scripts/ci_run_fast.py
```

---

## 5. 污染的 GIT_CONFIG_* 环境（改 `service._env` 后必跑）

```bash
QT_QPA_PLATFORM=offscreen \
GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=credential.interactive GIT_CONFIG_VALUE_0=false \
GIT_CONFIG_KEY_1=credential.guiPrompt GIT_CONFIG_VALUE_1=false \
  ./.venv/Scripts/python.exe -m unittest tests.test_rate_limit tests.test_security_hardening tests.test_token
```

---

## 6. 真机受限控制台编码（改 MCP/CLI 输出后必跑）

```bash
printf '{"jsonrpc":"2.0","id":1,"method":"initialize"}\n' | \
  GCM_MCP_ENABLE=1 PYTHONIOENCODING=cp1252 ./.venv/Scripts/python.exe -m gcm.mcp_server
# 期望：完整 JSON 响应、rc=0、无 UnicodeEncodeError
```

---

## 7. 压测（改幂等/并发/锁后必跑）

`tests/test_g69_notify_hardening.py::TestConcurrentIdempotency`
40 线程 + Barrier，同 payload 只允许发 1 次。**连续跑 30 次必须全绿**（曾因审计无写锁在 25 次里挂 3 次）。

---

## 8. 打包健康检查（发版前必跑，~1min）

```bash
./.venv/Scripts/python.exe -m PyInstaller --noconfirm Git-clone-Max.spec   # ~10min
./.venv/Scripts/python.exe scripts/build_portable_zip.py
./.venv/Scripts/python.exe scripts/health_check.py --json dist/health_check.json
```
期望：`version` 与 `__version__` 一致、`started_ok: true`、`artifacts_exist: true`。

---

## 9. 已确认**非缺陷**（别重复排查）

| 项 | 结论 | 证据 |
|----|------|------|
| `addCleanup(shutdown)` 后 `addCleanup(server_close)` | 只产生 `WinError 10038` 噪声，**不导致测试失败** | 单测复现 errors=0 |
| `test_g38_network` / `test_g381_host_tokens` 遍历 `GIT_CONFIG_*` | 按**键名**查找而非断言 index 0 → 环境无关 | grep 确认 |
| SQL 注入 | 除 PRAGMA 常量外全参数化，**无注入面** | 复查 |
| `Path("notify.log").with_suffix(".log.1")` | 3.10/3.14 均得到 `notify.log.1` | 实测 |
| `ClipboardWatcher` 传普通函数 | 走强引用分支并正常回调 | 实测 |
| 旧 settings.json 中已删字段 | 被 `_DEFAULTS` 正确过滤 | 实测 |
| 本机快集全绿（带 `data/`） | 不是「CI 说谎」，是环境差异 | 干净检出对照 |

---

## 10. G70 UI/UX 升级（2026-10-19 · v9.7.0）

```bash
# 质量闸
./.venv/Scripts/python.exe -m ruff check gcm       # All checks passed
./.venv/Scripts/python.exe -m mypy gcm             # Success（71 文件）

# 快集全量（最终）
rm -f .coverage
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m coverage run --source=gcm scripts/ci_run_fast.py
# Ran 1262 · failures=0 · errors=0 · skipped=3 · 覆盖 83%

# 本轮新增/重点
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_g70_ui_upgrade   # 34
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_g70_coverage     # 17
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_progress_ui tests.test_progress_search tests.test_g52_progress_table_extra
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_g69_regressions
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest tests.test_g56_api_extra tests.test_g56_api_write tests.test_g56_contract

# 性能基准
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe scripts/bench_g70_ui.py
# 500 行：add 299ms · update 5.3ms · 子控件 0 · QSS 缓存 0.19ms

# 真实 git E2E
./.venv/Scripts/python.exe scripts/e2e_smoke.py    # E2E_SMOKE_RESULT: PASS
```

不再需要重复跑：以上覆盖 UI 主题/断点/进度 delegate/只读 DB/API 分页。

## 11. G71 队列可观测性 / 事件流 / 诊断包（2026-10-19 · v9.8.0）

命令与结果（详见 `docs/验证记录-2026-10-19-G71事件流.md`）：

- `python -m ruff check gcm` → All checks passed（78 文件）
- `python -m mypy gcm` → Success（78 文件）
- `unittest tests.test_g71_event_stream` → **37 OK**
- 重试/失败面板/首启/HTTP/跨进程锁/进度 → **82 OK**（113s）
- 新增测试 + 引擎/E2E/帮助/文档守卫 → **71 OK**（295s）
- G70 UI/进度/首启/托盘/下载工具/主窗方法 → **85 OK**（36s）
- 快集全量 `coverage run --source=gcm scripts/ci_run_fast.py` → **Ran 1316 · failures=0 · errors=0 · skipped=3 · 覆盖 81%**（Windows 门禁 81）

未跑：快集全量、打包 exe、真实浏览器 EventSource、真机按钮点击。
原因与补偿见验证记录 §4。改以下模块时**至少**跑对应定向：

| 改动 | 必跑 |
|------|------|
| `app/event_bus.py` / `http_api.py` / `app/engine.py` 事件 | `tests.test_g71_event_stream` |
| `app/errors.py` / `app/retry_queue.py` / `ui/failure_panel.py` | `tests.test_g71_event_stream` + `tests.test_g52_failure_panel` + `tests.test_g52_retry_queue_extra` |
| `util/atomic_io.py` / `db/progress_file.py` | `tests.test_g71_event_stream.TestAtomicWrites` + `tests.test_g67_closure` |
| `git/service.py::_update` 拆分块 | `tests.test_g58_mirror_failover` + `tests.test_engine` |
| `ui/download_layout.py` / `ui/engine_factory.py` | `tests.test_g70_ui_upgrade` + `tests.test_download_tools` + `tests.test_g52_mainwindow_methods` |
| i18n 键 | `tests.test_g67_docs_freshness`（zh/en 同步） |

- G72 快集全量 → **Ran 1332 · failures=0 · errors=0 · skipped=3 · 覆盖 81%**（2026-10-19）

- G73 快集全量 → **Ran 1335 · failures=0 · errors=0 · skipped=3 · 覆盖 82%**（2026-10-20）

## G74 UI（2026-10-20 · v9.8.3）
- `tests/test_g74_ui_layout.py`（14）：主操作常驻/compact 快捷填充/管理日期列/设置导航/SpinBox 无箭头/
  标签透明/进度详情列/诊断 QSS/统计滚动/空校验隐藏/DLQ 建议/清单关闭/详情长路径。
- `scripts/ui_screenshot_audit.py`：38 张截图（`reports/ui-audit-final/`），改布局后**人工看关键图**。
- 本区域改动必跑：`test_g74_ui_layout` + `test_g70_ui_upgrade` + `test_g69_regressions`
  + `test_g36_ui` + `test_g49_i18n`。

## G75 UI 视觉系统（2026-10-23 · v9.9.0）
- 已跑：`ruff check gcm`(0) · `mypy gcm`(Success/85) · `tests.test_g75_visual_system`(43 OK)
  · UI/主题/i18n 17 模块(172 OK) · `scripts/ci_run_fast.py`(1392 tests / 0 fail / 4 skip / 82%)
  · `scripts/ui_screenshot_audit.py`（baseline 38 + 改后 38）· PyInstaller + portable zip + `health_check.py`
  · 打包 exe 真实 E2E（clone→fetched，HEAD 7fd1a60）。
- **不必重复跑**（本轮已证）：上述全部；改 UI/主题/字号/色板时只需跑
  `test_g75_visual_system + test_g74_ui_layout + test_g46_theme + test_themes + test_g70_ui_upgrade`（约 5s）。
- 仍需真机/CI：真机 DPI 视觉点检、CI 全矩阵、慢集、perf-baseline（本轮未触发）。

## G79b 终局审计（2026-10-24 · v9.10.2）

- 已跑（**含此前从未真跑过的项**）：`ruff`(0) · `mypy`(Success/87) ·
  `scripts/ci_run_fast.py`（**Ran 1439 · 0 fail · 0 error · skip 4 · 覆盖 82%**）·
  **慢集 `Ran 129 in 63.586s OK`** · `scripts/e2e_smoke.py`(PASS) ·
  `scripts/health_check.py`(version_match + started_ok 60s + repos.db) ·
  **打包 exe 真实 E2E**（cloned→fetched→无效输入 exit 2）·
  **本地 API/SSE 长连接**（`retry:` 帧 + 事件送达 + token/URL 凭据打码 + 快照 + 非回环拒绝 + 端口释放）·
  `scripts/bench_g70_ui.py`（500 行 add **15.56ms** · delegate **0** 子控件 · QSS 1.767→0.019ms · 启动 81.63ms）·
  `ui_screenshot_audit.py` **38/38 @100% 与 38/38 @125%** + 人工目检（1440×900 / 1024×768）·
  守卫族 `Ran 37 · OK`（含两次变异实验先红后绿）。
- **不必重复跑**：以上全部 —— 除非再改 `gcm/ui/main_window.py::_apply_layout_mode`、
  `gcm/ui/download_layout.py`、`tests/test_extra.py::test_check_latest_no_exe_asset`。
- 改这三处的**最小回归**（秒级）：
  `tests.test_g78_quick_scroll`（紧凑布局不变量）· `tests.test_extra.TestUpdaterExtra`（版本语义）。
- **新纪律**：改动 `_apply_layout_mode` 的隐藏清单后，**必须重渲染 1024×768 截图**目检 ——
  紧凑模式的问题在标准尺寸上完全看不见（本轮 F1 就是这么漏掉的）。

## G79 工程治理与配置真实性（2026-10-24 · v9.10.0）

- 已跑：`ruff check gcm`(0) · `mypy gcm`(Success/87) · `scripts/ci_run_fast.py`
  （**Ran 1438 · failures=0 · errors=0 · skipped=4 · 覆盖 82%**）
  · `tests.test_g79_repo_hygiene`（9 OK；首跑 4 fail）· `TestG69_18NoZombieSettingsFields`（2 OK；收紧后先红点名 depth）
  · 版本单源 11 OK · 旧 settings.json 兼容实测。
- **不必重复跑**：以上。改 `gcm/db/settings.py` 的字段集合时，只跑
  `tests.test_g69_regressions.TestG69_18NoZombieSettingsFields` + `tests.test_g79_repo_hygiene` + `tests.test_extra`（秒级）。
- **新纪律（写进守则）**：**新增/删除 Settings 字段后必须跑僵尸字段守卫**。它现在只认
  「从 `settings`/`s`/`owner.settings` 取的属性」与 `getattr`/`setattr`/`_save_field` 的字符串键 —— 
  同名局部变量不再能让字段蒙混过关。
- **发版即回归**：把版本写死进断言的地方会在下一个 minor 版炸一次（本轮 `test_g44_url_updater` 实证）。
  写「更新版本」类断言请用 `_newer_tag()` 这类动态推导。


## G80-B1（2026-10-24 00:12，批次 B1）— 已跑的验证，勿重复跑

| 命令 | 结果 |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m unittest tests.test_g80_contract -v` | 12 OK（改代码前 failures=5/errors=4） |
| `python -m unittest tests.test_g49_cli tests.test_g56_mcp tests.test_g56_mcp_extra tests.test_g44_secure tests.test_g44_secure_mainside tests.test_g71_event_stream` | 91 tests OK（9.7s） |
| `python -m ruff check gcm` / `python -m mypy gcm` | All checks passed / Success 87 files |
| MCP stdio 真机（空数据目录） | 4 个 tools/call 正常，且**未创建 repos.db** |
| 本地 HTTP API 出站打码（真起 `--serve`） | 3 个只读端点 0 明文凭据 |
| CLI 全局标志（3 组 + 对照） | `--cli FILE` / `--cli --portable FILE` / `--portable --cli FILE` / `--cli --minimized -` 全部「未提供仓库地址」exit 2 |

**改这块必跑**：`tests.test_g80_contract`、`tests.test_g49_cli`、`tests.test_g56_mcp*`、`tests.test_g44_secure*`、`tests.test_g71_event_stream`。


## 2026-10-25 · G80-B2/B3 全量快集（**已跑过，勿重复**）

| 命令 | 结果 |
|---|---|
| `coverage run --source=gcm scripts/ci_run_fast.py` | **Ran 1461 · failures=0 · errors=0 · skipped=4** |
| `coverage report --include="gcm/*"` | **TOTAL 82%**（门禁 Windows 81 / POSIX 80 → 达标） |
| `python scripts/health_check.py` | 7 项全 `[OK]`，elapsed 1661ms（exe/zip sha256、版本一致、离屏存活、建库） |
| `unittest tests.test_g80_hygiene` / `test_g80_contract` | 10 / 12 例 OK |

**注意**：快集第一轮曾红（`test_repo_detail.test_open_dir_posix_opener_via_mock`），
根因是「打开目录」实现收敛后补丁点失效（不是行为回归），已在 `741706f` 修掉；
若你看到旧日志里的 failures=1，那是修复前那一轮。


## 2026-10-25 · B8 之后全量快集（**已跑过，勿重复**）

| 命令 | 结果 |
|---|---|
| `coverage run --source=gcm scripts/ci_run_fast.py` | **Ran 1480 · failures=0 · errors=0 · skipped=4** |
| `coverage report --include="gcm/*"` | **TOTAL 82%** |

过程（两轮红→第三轮绿，均为机械副作用，非行为回归）：
1. 第一轮：`test_repo_detail`（open_dir 补丁点随实现收敛而失效）；
2. 第二轮：`test_g79_repo_hygiene`（`repo_db.py` 799→818 超 800 线 + 测试文件数 139→140 未同步）；
3. 第三轮绿。教训：**不要在快集跑的过程中改代码**（第二轮里 `test_g66_patch` 的 error 就是这样来的）。


## 2026-10-25 · G80 第四/五轮全量快集（**已跑过，勿重复**）

| 轮次 | 触发 | 结果 |
|---|---|---|
| 第 4 轮（B4-1/B4-3 后） | 检出校验 + HTTP 硬化 | **Ran 1495 · failures=0 · errors=0 · skipped=4** · 82% |
| 第 5 轮（B4-2 后） | 安装包校验 | **Ran 1507 · failures=0 · errors=0 · skipped=4** · 82% |

累计教训不变：改代码别和跑测并行；守卫红先查是不是自己这轮的机械副作用。


## 2026-10-25 · CI 三连修（413 用例的平台差异）

tag v9.10.3 push 后 CI 全平台跑，Windows/Linux/macOS 唯独 macOS 红在
`test_oversized_body_is_413_and_not_read`。三轮实测（每轮 errno 都不同）：

| 轮 | 断言 | macOS 实际 | 结果 |
|---|---|---|---|
| 1 | 只收 HTTPError(413) | URLError(Errno 32 Broken pipe) | 红 |
| 2 | 收 32 但文案 "Broken pipe" | URLError(Errno 54 Connection reset by peer) | 红 |
| 3 | 只收 54 文案 | URLError(Errno 32 Broken pipe) | 红 |
| 4 | **errno 无关**：broken pipe 或 reset by peer 皆可 | — | 待验证 |

教训：**跨平台网络测试不要锁具体 errno/文案** —— 服务器关闭连接时客户端收到
EPIPE 还是 ECONNRESET 是 OS 内核时序决定的，同一平台都会变。断言应该锁定
**行为**（服务端没有吞下超大 body），不是**表象**（哪个 errno）。


### push 前必跑守卫族（2026-10-25 补，S3 轮 CI 红两次后立规）

改 `gcm/ui/main_window.py` 或新增 handler 后，push 前必须本地跑：
`tests.test_g79_repo_hygiene`（行数/文件数/超限集合）+ `tests.test_g80_hygiene`
（except 预算）+ `tests.test_g67_docs_freshness`（版本漂移）——这三族是
「文档/基线与代码同步」的守卫，本地绿 CI 才可能绿。
（S3 轮两次 CI 红：一次版本残留、一次行数+except 基线漏同步。）

## 2026-11-24 · Rev20 / v9.22.0
- 快集：`coverage run --source=gcm scripts/ci_run_fast.py` → 2378 tests, failures=0, errors=0, skipped=4, TOTAL 81%。
- 扩大回归：13 个受影响模块 189 tests OK；版本/契约/changelog 13 tests OK。
- 四轨：UI 截图 34 张（`reports/ui-v9220/`，pixel_diff vs `ui-v9200-audit2` ok=True 无回归）；`realcalls_rev17.py` PASS；`e2e_smoke.py` PASS；`test_g56_contract/test_g84_mcp_resources/test_g71_event_stream` 66 tests OK。
- 真机：双屏 2560x1600@150% + 1920x1080@100%；主窗跨屏到副屏无裁切；设置页“单仓失败率(%)”可见；后台任务面板新按钮可见可达。拔屏/贴靠/读屏器/触摸屏未实测，归 beads 13k/cuz。
- 发布：CI run 45261302271 全绿；tag v9.22.0；Release id 455946026；exe/zip 双资产服务端 sha256 一致。

## 2026-11-26 · Rev22 发布后增量补审计（HEAD 671938f，v9.24.2）
- 触发：v9.24.2 发版放行证据（2444 例）早于 HEAD 两个提交（1ba9637 / 671938f），补验当前事实源。
- 闸门：ruff 0 · mypy 161 文件 Success · doc_drift DRIFT 0 · 快集 **2447 例 0 失败 0 错误 skipped=6**（=2444+新守卫 3）。
- 定向：test_exc_dump / test_main / test_b2_instance_bus 24 例 OK（覆盖 threading.excepthook 与单跑顺序修复）。
- 截图：ui_screenshot_audit 38 张 exit 0；输出目录 reports/ui-audit/（.gitignore 的 `reports/ui-*/` 已覆盖，不入库）。
- 契约冒烟：`--cli --json` 无效输入 → exit 2 + 结构化 JSON（version/ok/invalid 齐全）。
- 静态：gcm/ 无 TODO/FIXME（「占位」均为骨架/SQL/去重语义）；无生产代码改动，未跑 reviewer。
- 结论：无 P0/P1；发版与 B4/B5 仍为待用户决策项。证据 `evidence/rev22-head-audit.json`。

## 2026-11-26 · 挂机收菜轮（HEAD efc4155 + SystemExit/Qt-handler 修复）
- 快集三次：2448 绿 → 2451 红（vulture 死参数 + test_main fake 缺符号，自查引入当轮修复）→ **2451 绿 / 81%**（21580 stmts）。
- 定向 51 例 OK；GUI main() 路径冒烟 `MAIN_RC=0`（真实 Qt 警告落盘）；CLI --json 契约 OK。
- 教训：新增跨模块导入行必须同步 `test_main` 的 sys.modules fake（同类顺序依赖第二例，第一例是 671938f 的 instance_bus）；vulture 门禁在快集内，删参数/删符号前先本地跑 `tests.test_g84_quality_gates`。

## 2026-11-30 · Rev24 / v9.26.0（B1+B3+B5+7bo+审计修复 30 项）
- 快集：2498 例（发版门禁终值见 evidence/rev24-batch.json）；覆盖率 81%（Windows 门禁 81，POSIX 80）。
- 新增守卫：tests/test_rev24_fixes（38 例：B3 深路径 file:// E2E、空仓复活、MCP 协商/structuredContent/坏帧、队列单批、预检只认成功、退避接线、DB 导入事务/剥凭据/last_sync_at、告警双格式、release 末次重试、archive 相对路径、CLI 旗标顺序、HTTP 裸 socket Content-Length、UI 撤销/并发标签/end_bulk）。
- 定向回归：engine/队列 74 · git 层 102 · db/prune/alert 86 · UI/settings 112 · 契约/事件/重试 188 · MCP 58 全 OK。
- 门禁：ruff 0 · mypy 162 文件 Success · DRIFT 0 · I18N OK · export_contract --check OK。
- 真机：混合 DPI 双屏（跨屏 150%→100%、900x480 钳制裁 约690x414、首启清单完整），evidence/rev24-ui-smoke.json。
- 坑：bump 会机械改写 README 沿革标注（v9.25.0 能力上线版本被改成新版本）——已还原并进 docs_freshness 白名单；白名单理由不得含当前版本字面量（撞 g84 载体覆盖守卫）。except 预算与 i18n 字数均按出现次数计——复用常量/既有字面量。

- 2026-12-01 补记（v9.26.0 发布后 CI 教训）：①**任何被跟踪文件（含 scripts/、测试白名单理由、
  HTML 报告、注释）不得出现当前版本号字面量**——g84 载体覆盖守卫按全文扫描，本次两犯
  （docs_freshness 白名单理由、publish_release.py 注释）各红一次 CI；写法用「首发实测」
  代替版本号。②publish_release 的草稿探测回退必须 getattr(repo,'get_releases') 守卫
  （test_publish 桩无此方法）。③Immutable Releases：draft 资产下载 404、/releases/tags
  不见草稿、update_release 需显式 name/message 且发布 PATCH 不带 tag_name。

## 2026-12-11 · Rev25 / v9.27.0（计划落地：主题对比度 / 几何矩阵 / 忙态 / 基准）
- 快集两次：首跑红 4 模块（预期：改码后未同步 README/CLAUDE/architecture 数字、测试数 238→241、winget 清单待重建）→ 全部同步后 **2514 例 · 0F · 0E · skip6 · 82%**（门禁 81）。
- 全量 discover：**2643 例 OK（skipped=4）**，423s（`evidence/rev25-discover.log`）。
- 新增守卫：`test_rev25_theme_contrast`（10）/ `test_rev25_layout_matrix`（2，含隐藏/压扁变异自检）/ `test_rev25_busy_wiring`（4，断言执行中禁用 + 结束后恢复）；`scripts/bench_result_flush.py`（500 条回灌 p95 12.2ms / over_100ms 0）。
- 门禁：ruff 0 · mypy 162 文件 Success · DRIFT 0 · 截图 40 张 exit 0 · CLI 契约 exit 2 + JSON · E2E PASS · health 热启动 1804ms（冷 6810 首解包+杀软）。
- 坑：①PyQt6 6.11 的 `QAccessibilityHints.contrastPreferenceChanged` 只暴露为 builtin method（无 `.connect`）——只能读属性，动态响应靠窗口激活重查；②`bump_version` 的改后自证会要求 changelog 已有目标版本条目：顺序必须是 `changelog new` → `changelog build --version X` → `bump --write`（先 bump 会回滚）；③except 预算 823 只降不升：新平台探测用 getattr 链、不写 try/except；④新增测试文件必须同步 `_EXPECTED_TEST_FILES` + README/CLAUDE 数字，否则快集红。
- 版本/打包：3 碎片聚合 9.27.0（15 载体）→ PyInstaller → 便携 zip（488 条目）→ winget 按新产物重生成（exe sha abe6a33a…）。
- **发布上传坑（2026-12-11 实测，可复用）**：本机发 GitHub Release 资产时，走 127.0.0.1:10808 代理上传
  `uploads.github.com` 会空闲停滞（约 16 KB/s，`gh release upload` 报 HTTP 408；`publish_release.py`
  在 900s 内部超时后退出）。处置：`curl -L --noproxy '*' -X POST -H "Authorization: token $(gh auth token)"
  -H "Content-Type: application/octet-stream" --data-binary @dist/Git-clone-Max.exe
  "https://uploads.github.com/repos/lza6/Git-clone-Max/releases/<id>/assets?name=Git-clone-Max.exe"`
  直连 38s/43MB 成功（HTTP 201），zip 47s；随后 `gh api -X PATCH releases/<id> -F draft=false` 正式发布。
  发布后仍需从 Release 独立下载 + sha256 比对 + 下载产物 health_check（本轮 `v9270-health-release.json` smoke 2805ms）。

## 2026-12-11 · Rev25.1（四轨补齐 + 处刑复审闭环）
- 四轨：UI 真点击 17 项（`evidence/ui-click-rev25.json`）；真实调用 CLI dry-run/MCP 握手/HTTP-SSE；
  dist exe 隔离真克隆+二次更新+真下载 15,630,336B+GUI 建库（`evidence/exe-e2e-rev25.json`）；像素基线重定 40 张后 verify 0。
- 两轮独立复审（本地 `claude -p --tools "" --effort low`，prompt 走 stdin 文件）：
  UI 判「不通过」4 条必修 → 全部修复（120px 余量改无条件、守卫补 1240×840/1440×900、截图终态行去进度条、
  Rev13 注释纠偏）；核心判 CONDITIONAL PASS → R1 直连兜底后不再走坏代理查资产、R2 `write_txn` 记录
  `started` 不代提交外层、R3 补 v9 失败停在 8、R4 旧 keyring 单槽的 proxy 串迁回（token 置空）。
- 复审另收窄 FTS 降级判据：只有 `no such module/tokenizer` 才降级；锁冲突/磁盘满上抛，不再把暂时性
  失败永久固化为降级版本。删掉无调用点的 `_decrypt_or_keep`。
- 坑：复审输出被后台超时杀掉过一次（文件 0 字节）——长 prompt 用 `run_in_background` + 30min 以上超时，
  完成判据是输出文件非空且含 Verdict，不是进程还在。
- 终轮门禁：快集 **2529 · 0F · 0E · skip6 · 81%**（`rev251-fast5.log`）；全量 **2658 OK(skip4)**
  591s（`rev251-discover2.log`）；ruff 0 / mypy 162 Success / DRIFT 0 / I18N OK。
- 发布：commit `0d21097` → tag `v9.27.1` → Release `478324428`；exe 43,957,751B
  sha `bee7a15f…`、zip 84,246,077B sha `d60bb766…`；API `asset.digest` 与本地一致；
  断点续传独立下载 exe 后 sha 一致，下载产物 health smoke 1803ms。
- E2E 网络坑：10808 代理对 `objects.githubusercontent.com` 大文件持续截断
  （10.4MB / 12.9MB），产品正确 rc=1 并保留 `.part`；E2E 对 GitHub 域设 `NO_PROXY`
  直连完成 15.6MB，并把“只认非 `.part` 文件”写进验收脚本。

## 2026-12-16 · Rev26 / v9.27.2（预算贯穿 / Git 状态恢复 / 校验异步 / tag 触达打包）
- 快集终轮（复审修复后）：**Ran 2536 · 0F · 0E · skip6 · 81%**（`evidence/rev26-fast-r2.log`）；
  复审修复后定向回归 168 例 OK（`evidence/rev26-targeted-r2.log`）；ruff 0 / mypy 162 Success / DRIFT 0 / I18N OK。
- 四轨：UI 真点击 25 项（`evidence/ui-click-rev26.json`）；截图 40 张 + 基线重定后 verify 0；
  真实调用（CLI 矩阵 8/8 + quickstart 3 OK + MCP 三跳 PASS）；dist exe E2E 11/11（真克隆/二次 fetched/
  真下载 gh 2.107.0 MSI 15,630,336B 头 d0cf11e0a1b11ae1/GUI 冒烟）；独立复审四域 + 第 2 轮（D1 第 3 轮）
  全部 PASS（`evidence/code-review-rev26-*.md`）；深度审查 `evidence/rev26-deep-audit.md`。
- 压测：`bench_result_flush` p50 6.526ms / p95 8.975ms / over_100ms 0；64MB 校验异步压测 GUI 最大停顿 14.3ms
  （`evidence/rev26-bench-verify-async.json`）。
- 复审修复要点：`_repository_state` 只在「无用户文件可清」时判 invalid（`.git`+用户文件探测失败 → unknown，
  不删目录）；`_git_out` 带 longpaths；本地 upstream 用 `%(upstream:short)` / `remote=="."` 返回短名；
  预算耗尽 4 用例补 `seen` 断言；ui_click 迟到日志按 `logs_before+1` 隔离；`test_publish` 补 `workflow_dispatch`
  与 `needs:` 断言；CLAUDE.md 常量名纠为 `ACCEPTED_OVERSIZED`。
- 坑：①旧截图基线（0d21097）与自身代码不一致（同 commit 临时工作树复跑同样差 31.8%，旧 1440×900 缺快捷填充行）
  → 重定 40 张；②`health_check`/E2E 会留下托盘 exe 进程，重新 PyInstaller 前必须先 `taskkill`；
  ③复核「不可达」类驳回要给出构造路径的钳制证据（`GitService.__init__` 等），否则复审不会放行。
- 产物（复审修复后重建）：exe 43,993,253B sha `efbf94ed…`、zip 84,303,856B sha `4fbcb644…`；
  health `started_ok=true` smoke 1803ms（`evidence/v9272-health-local.json`）。
- 发布与 CI（提交 `f3124f8` → `2d84c27` → `38e87ef` → `2fbabcf`）：Release v9.27.2 已发布（id 484624694）；
  独立直连下载 exe/zip sha256 与 API digest 一致，下载 exe health_check `started_ok` smoke 2305ms
  （`evidence/rev26-download-verify.json`、`evidence/v9272-health-release.json`）。CI 修复：`gen_winget_manifest.py`
  强制 UTF-8（Windows runner cp1252 打中文崩）；反证对照容忍半截 JSON（macOS）；`ci_run_fast.py` 装 Qt 槽异常钩子 +
  `QT_FORCE_STDERR_LOGGING=1`。main CI run **49802847958 全绿**（windows 2536 0F/0E skip12，三平台+slow+fast-smoke+
  e2e-smoke+perf-baseline success）。tag run 49776126199 因 Immutable Releases 不可重跑，红在修复前的打印编码。

## 2026-12-17 · 终局审计第二轮（v9.27.2 代码 + 两处小修）
- 守卫/文档/CI 相关（终轮，含新守卫）193 例：`unittest tests.test_publish tests.test_c1_wiring tests.test_g81_knowledge tests.test_g67_docs_freshness tests.test_g84_bump_version tests.test_g66_patch tests.test_g81_changelog tests.test_g80_hygiene tests.test_g84_quality_gates` → Ran 193 OK (skipped=1)（`evidence/rev26-audit2-guards.log`）；`doc_drift_check` → DRIFT 0（审计前基线为 180 例，修完新加 g84_quality_gates 后复跑 193）。
- 真实调用重跑（9.27.2 代码）：`scripts/realcalls_rev17.py` → VERDICT PASS，握手 v9.27.2（`evidence/realcalls-rev17.json` 刷新）；`scripts/realcalls_quickstart.py` → cli_dry_run / mcp_handshake / http_sse 3 OK（`evidence/rev21-quickstart.json` 刷新，`version_tail` 9.27.2）。
- 新修 1：`GcmApiServer.allow_reuse_address = sys.platform != "win32"`（Windows 上第二个 `--serve` 不再抢占同端口，返回 2）；守卫 `tests.test_g66_patch.TestHttpApiBindHardening.test_second_server_same_port_rejected`（负控：`allow_reuse_address=True` 时二次绑定成功复现 bug）；`test_g56_api_extra/write/contract`、`test_g69_security_fixes` OK；ruff/mypy 绿。
- 新修 2：`scripts/select_tests.py` 入口 stdout/stderr 强制 UTF-8（cp1252 控制台打中文不再 `UnicodeEncodeError`）；守卫 `tests.test_g84_quality_gates.TestSelectTests.test_cp1252_console_does_not_break_cn_output`（`PYTHONIOENCODING=cp1252` 子进程 exit 0）；负控：同环境直接 `print` 中文复现异常。
- CI 终态（当时）：main @ `3d817c8` run 49828638777 success（windows 一次过；macos 两次 runner 分配取消后 rerun 绿）；`051f602` 的 run 49821272172 windows 在 `test_themes` 静默 exit 1 连续两次（051f602 与 3d817c8 之间唯一失败）。

## 2026-12-17 · Rev27 / v9.27.3（C6 更新校验按资产 digest + 发布）
- 定向（7 模块，含 C6 新测）113 例：`unittest tests.test_g44_url_updater tests.test_g80_verify_file tests.test_rev17_release_fetch tests.test_g76_wiring tests.test_g75_update_flow tests.test_update_auto tests.test_themes` → Ran 113 OK（`evidence/rev27-targeted.log`，审查修复后复跑）。
- 版本/文档/守卫集 215 例：`unittest tests.test_g66_patch tests.test_g67_docs_freshness tests.test_g81_changelog tests.test_g80_hygiene tests.test_g84_bump_version tests.test_g84_quality_gates tests.test_g79_repo_hygiene tests.test_g80_boundaries tests.test_g80_contract tests.test_g69_regressions tests.test_publish` → Ran 215 OK (skipped=1)（`evidence/rev27-postbump-guards.log`）。
- 快集全量 + 覆盖率（审查修复后）：`coverage run --source=gcm scripts/ci_run_fast.py` → **Ran 2555 · 0F · 0E · skip6**；`coverage report` → TOTAL 22169 3696 5764 1011 **81%**（`evidence/rev27-fast.log`、`evidence/rev27-coverage.txt`）。
- 静态/漂移：`ruff check gcm` 0；`mypy gcm` 162 files Success；`doc_drift_check.py` DRIFT 0；`changelog.py check` 102 条 0 碎片；`gen_winget_manifest.py --check` OK；`build_portable_zip.py --check` OK。
- 负控（4 项，均预期红）：worker 去掉 `digests_out=` → `TestCheckNowDigestsWiring` 1 failure；`updater` 无 fetcher 分支去掉 `digests_out.update` → `test_default_path_fills_digests_out_without_fetcher` 1 failure；删 `expected_sha_for_file` 同名分支 → `test_same_name_wins_case_insensitively` 1 failure；去大小写折叠 → 同用例 1 failure（改后已还原）。
- 活数据复现：真实 v9.27.2 Release 的 zip sha `4fbcb644…`，旧逻辑预期（body 首个 sha = exe `efbf94ed…`）→ mismatch；新逻辑按资产名取 API digest → match（`evidence/rev27-c6-realdata.json`）。
- 真实 E2E/验收：dist exe E2E 11/11（`evidence/exe-e2e-rev27.json`，已脱敏）；UI 点击 25/25（`evidence/ui-click-rev27.json`）；`realcalls_rev17.py` VERDICT PASS（握手 9.27.3）、`realcalls_quickstart.py` 3 OK（`evidence/realcalls-rev17.json`、`rev21-quickstart.json` 刷新）；本地 health `started_ok=true` smoke 1803ms（`evidence/v9273-health-local.json`）。
- 构建：exe 44,004,469B sha `790d8881…c67eea`；portable.zip 84,322,477B（488 条目）sha `d247790e…0de6d5f`。
- 发布与 CI：main `9eaad14` → run 49912372989 success（三平台 test 一次过 + e2e/fast/slow/perf）；tag `v9.27.3` → run 49914759920 success（packaging；tag 打包首次全绿）；Release 485518023；独立 `gh release download`（经本机 HTTPS_PROXY；直连 `curl --noproxy '*'` 被重置）双资产 sha256 与 API digest 一致，下载 exe health `started_ok` smoke 1802ms（`evidence/rev27-download-verify.json`、`v9273-health-release.json`）。
- 未重跑：全量 discover（本轮只改 C6 三处 + tests，快集 2555 已含全部改动模块）；70MB 级 discover 由 CI slow job 覆盖。

