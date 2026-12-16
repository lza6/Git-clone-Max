# test_ledger — 接缝注册表与测试状态

> 目的：回答两个问题 ——**「这条链路哪个测试证明它通」** 与 **「哪个接缝没被覆盖」**。
> 与 `.agent/memory/tested-scope.md` 分工：那边是**怎么跑**（命令/耗时/非缺陷），
> 这边是**跑了证明什么**（接缝 ↔ 用例 ↔ 最后结果）。
> 只记录本轮真实运行过的结果；引用历史结果必须标日期。

**最后更新**：2026-12-17（v9.27.3：Rev20 新增 S66–S68 感知调度投放、队列时间窗 UI、告警阈值设置）。各接缝的**引入版本**写在下表 S 行的括号里 —— 这里不再堆版本沿革（堆一行会让每次发版都撞版本守卫，且读者也读不出哪条是什么时候加的）。

---

## 1. Seam Registry（接缝注册表）

接缝 = 两个模块/进程/格式之间的边界。**断链几乎总是发生在这里。**

| ID | 接缝 | 生产侧 | 消费侧 | 契约要点 | 守卫用例 |
|----|------|--------|--------|---------|---------|
| S01 | 原始输入 → URL 解析 | `ui/main_window` 输入区、文件导入 | `app/url_lib.parse_urls` | 跳过 `#` 注释；支持 6 平台 + SSH + 短格式；错误逐条回显 | `test_themes.TestThemeLogAndHighlight.test_maybe_validate_url` · `test_url_lib*` |
| S02 | 引擎 → git 子进程 | `app/engine` | `git/service.GitService` | `encoding="utf-8", errors="replace"`；`GIT_CONFIG_*` **追加**不覆盖；代理/令牌注入 | `test_g66_patch.TestSubprocessTextDecoding` · `TestG69_18NoGitConfigEnvPollution` |
| S03 | worker 结果 → SQLite | `app/engine._on_result`（单线程写） | `db/repo_db` | `BEGIN IMMEDIATE` + `busy_timeout=30000`；参数化查询；**所有 mixin 写方法走 `write_txn`**（失败 rollback 不留悬挂事务）；`_begin_immediate` 用 `in_transaction`，锁错误原样上抛（Rev25.1） | `test_g67_closure` · `test_db*` · `test_rev25_db_hardening` |
| S04 | DB → UI 模型 | `db/repo_db` | `ui/progress_table` · `ui/manage_model` | 行数/列语义一致；越界补行；**过滤条件必须被视图消费**；过期行有颜色角色 | `test_progress_ui` · `test_g67_closure`（重投复用批次上下文）· `test_g69_wiring_gaps`（过滤/高亮/收藏黑名单）· `test_g53_radar`（雷达图+统计中心挂载） |
| S05 | 设置控件 → 落盘 | `ui/settings_panel` | `db/settings.SettingsStore` | 每个控件都有保存回调；敏感字段加密（token/host_tokens/ssh_key/**proxy**）；跨进程锁；pid/tid 唯一 tmp 名 | `test_g68_settings_ui` · `test_g67_closure.TestCrossProcessLock` · `TestG69_18WiringClosure` |
| S06 | 设置字段 → 消费方 | `db/settings.Settings` | 引擎/扫描器/调度器 | **只写不读 = 用户改了没用**；只读不写 = 用户够不到；告警间隔/IM 改完必须即时生效 | `TestG69_18WiringClosure` · `TestG69_18NoZombieSettingsFields`（AST）· `test_g69_wiring_gaps.TestAlertScannerReconfigure` |
| S07 | 后台线程 → GUI | `AlertScanner`/`ReportScheduler`/扫描线程/Star 拉取 | `ui/main_window` 槽 | 只能 `emit`，槽回主线程；对已销毁 QObject emit 必须被弱引用包装挡住 | `TestG69_18ScanWorkerStopsBeforeEmit` · `TestG69_18LogBufferTimerIsActivityArmed` · `test_g69_wiring_gaps.TestStarredImport` |
| S08 | Webhook 发送 | `app/notify.maybe_notify` | 外部 HTTP | 600s 幂等（锁内查重+占位，失败撤销）；审计只记 `scheme://host`；重试 1 次 | `test_g69_notify_hardening`（16，含 40 线程并发） |
| S09 | 进度持久化 / 续跑 | `app/engine` | `db/progress_file` + `util/filelock` | 原子写（tmp+replace）+ **跨进程**锁；`shutdown` 后不残留 in_progress | `test_g67_closure.TestShutdownClearsInProgress`（高负载偶发） |
| S10 | 数据目录解析 | `gcm/__main__.get_data_dir()` | 所有模块 | **唯一来源**；安装版必须读 `%APPDATA%`，不得自拼 `<exe>/data` | `TestG69_18DiagnosticsWiring` · `test_g67_closure.TestExtraHostsUsesRealDataDir` |
| S11 | Agent 接入面 | `gcm/cli.py` / `mcp_server.py` / `http_api.py` | 外部 agent | 退出码 0/1/2（MCP 未启用=3）；`--json` schema 稳定；MCP 默认只读；HTTP 只绑回环 | `test_g56_mcp*` · `test_g56_contract` · `test_g56_cli_json` · `test_g56_api*` |
| S12 | 打包 → 发布 | `Git-clone-Max.spec` → PyInstaller | `scripts/publish_release.py` / Release | 版本常量单源；双产物；服务端 sha256 一致；健康检查真启动；**代理上传 408 时 curl 直连兜底**（token 不进 argv，Rev25.1） | `test_g66_patch.TestPackagingVersionSync` · `test_rev25_publish_fallback` · `scripts/health_check.py`（人工） |
| S13 | 归档 | `git/archive.py` | 文件系统 | 失败不静默；路径不越界 | `test_g56*` / `test_archive*` |
| S14 | i18n | `gcm/i18n/zh.py` / `en.py` | `tr()` | 新增 key 必须两边都有；缺失回退中文 | `test_g67_docs_freshness` 相关用例 |
| S15 | 镜像备援 → git | `app/mirrors.py` · `app/mirror_probe.py` | `git/service.py` 的 clone/fetch | 仅 HTTPS + 无凭据（含全局 `http.*extraHeader`）；探测用 `git ls-remote`（**不能用 HTTP HEAD**）；源站永远最后；**origin 永远是源站**（镜像只记 `gcm.mirror`）；认证头 URL 作用域；更新回退先探测、`retries=0` | `test_g58_mirror_failover`（43，含真实 git E2E） |
| S16 | 主题 token → QSS/自绘控件 | `ui/theme.py` | 全部 UI | 语义色 `on_accent`/`border_strong`/`success`；文本 ≥4.5、边界 ≥3；自绘控件取 `current_palette()` | `test_g70_ui_upgrade.TestSemanticContrast/TestQssContract` · `test_g46_theme` |
| S17 | 进度数据 → delegate | `ui/progress_table.py` | `ProgressDelegate` | engine index 经列 0 `UserRole+1` 反查；进度：engine 100ms 心跳 + UI 250ms 窗口（progress 通道当前无生产者，见 known-issues Rev25）；detail 300ms 合批、逐行 `setData`（每窗 ≤ 并发数）；0 个子控件；结果回灌实测 p95 12.2ms / over_100ms 0（`evidence/rev25-bench-result-flush.json`） | `test_g70_ui_upgrade.TestProgressDelegate` · `test_progress_ui` · `test_g69_regressions.TestProgressRowsMatchRepoWhileSorting` · `scripts/bench_result_flush.py` |
| S18 | 窗口尺寸 → 布局 | `ui/layout.py` | `MainWindow` / 8 个对话框 | 逻辑像素断点；按 `availableGeometry` 夹取；Compact 折叠；对话框 90%×85%；**折叠阈值计入快捷填充行 + 紧凑档余量，常见尺寸结果表 ≥7 行**（Rev25.1） | `test_g70_ui_upgrade.TestLayoutBreakpoints` · `test_rev25_layout_matrix.TestLayoutMatrix.test_results_floor_realistic_fixture` |
| S19 | HTTP 分页 → SQLite | `http_api.py` | `db/repo_db.list_repos_page` | `limit` 1..5000、`offset≥0`；`total/truncated`；只读连接跳过建表/迁移；错误不回显路径 | `test_g70_ui_upgrade.TestRepoDbPaging/TestReadonlyDatabase/TestHttpApiPaging` · `test_g56_api*` |
| S20 | 引擎 → EventBus → SSE | `app/engine.py` | `app/event_bus.py` · `http_api._stream_events` | 发布不阻塞/不抛；有界缓冲 + 回放 + 类型过滤；出站打码；慢订阅者丢最旧并计数；SSE 心跳/断开清理 | `test_g71_event_stream.TestEventBus/TestSseEndpoint/TestEnginePublishesEvents` |
| S21 | 错误分类 → 重试/UI | `app/errors.classify_error` | `app/retry_queue.py` · `ui/failure_panel.py` · `ui/retry_panel.py` | 唯一判据：429/5xx 可重试；401/403/404/磁盘满/平台限制不可；三段式文案 | `test_g71_event_stream.TestErrorModel/TestRetryQueueVisibility` · `test_g52_failure_panel` |
| S22 | 原子写 → 所有 JSON 持久化 | `util/atomic_io.write_text_atomic` | progress/history/lists/concurrency_state | 唯一 tmp + flush/fsync + 目录 fsync + 替换退避；并发不丢更新、无 tmp 残留 | `test_g71_event_stream.TestAtomicWrites` · `test_g67_closure.TestCrossProcessLock` |
| S23 | 诊断包 | `app/diag_bundle.py` | 主窗口/诊断对话框 | 只含已打码文本；manifest 版本/时间/文件清单；zip 原子落盘 | `test_g71_event_stream.TestDiagBundle` |
| S24 | 批次状态机 | `app/batch_state.py` | `app/engine.py` | queued→running→终态；终态不可回退；幂等计数；非法转换计数可观测 | `test_g71_event_stream.TestBatchState/TestEnginePublishesEvents` |
| S25 | 设置 → GUI 内置本地 API 生命周期 | `db/settings.local_api_*` · `ui/settings_panel` | `ui/main_window._apply_local_api_settings` | 改开关/端口立即启停；只绑回环；关窗释放端口；失败只日志不拖垮 GUI | `test_g71_event_stream.TestLocalApiSettings` · `test_g68_settings_ui` |
| S26 | EventBus 快照 → 事件流 UI | `app/event_bus.snapshot` | `ui/event_panel` | 默认隐藏进度事件；类型过滤纯函数；刷新/复制 JSON；写入与消费都接线 | `test_g71_event_stream.TestEventPanel` |
| S27 | 日志出口 → app.log 文件 | `app/applog.py` | 磁盘文件 | Formatter 层统一 redact；token/URL 凭据/路径变体不落明文；普通日志不变 | `test_g72_hardening.TestLogRedaction` |
| S28 | SSE 续传/背压 | `http_api._stream_events` | `app/event_bus.since/oldest_seq` | `Last-Event-ID` 优先、精确 seq 补发、`history-truncated`；并发上限 503；30s 写超时；订阅者 dropped/qsize | `test_g72_hardening.TestSseG72/TestEventBusG72` |
| S29 | 原子替换 → Windows 瞬时占用 | `util/atomic_io.replace_with_retry` | progress/settings/history/lists/diag | mkstemp O_EXCL；winerror 5/32/33/1224 退避；非瞬时错误立即上抛并清理 tmp | `test_g72_hardening.TestAtomicHardening` |
| S30 | DLQ → 重新入队 | `app/retry_queue.requeue_dropped` | `ui/retry_panel` | dropped 记录保留 spec 字段；重新入队 attempts=0、立即到期、不丢 @tag/folder | `test_g73_dlq` |
| S32 | 设置写侧 → 字段（G76 收口） | `ui/settings_groups` + `ui/settings_actions` | `db/settings.SettingsStore` → 引擎/调度器/关窗行为 | 控件 → 保存回调 → **落盘** → 消费方四段都要通；需要执行命令的字段（克隆后钩子）必须二次确认且默认 No；不可逆操作（数据目录迁移）在任务运行中必须拒绝；设置模块行数 ≤800 | `test_g76_wiring`（23）· `test_g68_settings_ui`（含 `EXPECTED_WIDGETS`） |
| S33 | 视觉系统 token → 渲染（G75 收口） | `ui/palettes` + `ui/typography` + `ui/qss_build` + `ui/status_pill` + `progress_delegate` | QSS 字符串 / QPainter 自绘 / 托盘图标 / 日志高亮 | 颜色只有一个来源（`current_palette()` 含强调色预设）；字号阶梯严格递减；四主题对比度达标；状态形状互不相同且能真画出像素；进度刻度坐标可断言 | `test_g75_visual_system`（46）· `test_g46_theme` · `test_themes` · `test_g70_ui_upgrade` |
| S34 | **可重建产物 → git 索引**（G79 收口） | `scripts/ui_screenshot_audit.py <dir>` · `PyInstaller` · 本地运行时目录 | `.gitignore` · `git ls-files` | ①截图/构建产物一律不入库（白名单 `docs/screenshots/`）；②根目录顶层条目必须登记（新增即红）；③超 800 行模块集合必须**等于**登记集合（拦「悄悄多出第 4 个」）；④README/CLAUDE.md 声称的测试文件数必须等于实测 | `test_g79_repo_hygiene`（9 项，含白名单未空/无反查空转的变体断言） |
| S35 | **已克隆目录 → 仓库画像 → DB → 详情页/统计页**（G81 / N-6） | `app/knowledge.probe_repo_profile`（纯函数，零 LLM）· `app/worker` 成功后探测 | `db/repo_profile`（`repos.profile_json`，schema **v5**）→ `cli._result_dict` / `event_bus` 事件 / `ui/repo_detail_dialog` / `ui/statistics_dialog` | ①探测**绝不抛**（失败只放弃画像，不能把成功的同步变失败）；②裸仓库（`checkout_state=="skip"`）不探测；③只读本机目录，不联网、不调 LLM；④`from_json` 对坏数据退化为空画像；⑤迁移 v4→v5 幂等（列不得重复添加）；⑥画像字段**不参与任何判定**，只用于展示/导出 | `test_g81_knowledge`（21：探测 9 + 持久化 5 + 接线/变异 7） |
| S36 | **改动碎片 → changelog 聚合 → 版本单源**（G81 / N-4，构建期接缝） | `changelog.d/<slug>.<category>.md` | `scripts/changelog.py build` → `gcm/_changelog_data.ENTRIES` → `gcm.__changelog__` | ①`__changelog__` **必须就是** `ENTRIES`（同源，不得复制一份）；②首条必须以当前 `__version__` 开头；③`gcm/__init__.py` 只放版本契约（<40 行，回涨即红）；④碎片命名 `<slug>.<added|changed|fixed|internal>.md`；⑤`build` 同输入必产出同顺序（可重放）；⑥非法版本号退出码 2 且无副作用 | `test_g81_changelog`（9） |

| S37 | **引擎 → 重试队列（key 契约 + 跨进程读改写）**（G82 / A5-2） | `app/engine._record_retry_failure` / `_clear_retry_success` | `app/retry_queue`（key=`owner/repo[@ref]`，`_rmw()` 同一跨进程临界区） | ①写路径必须经 `_rmw`（源码级守卫 test_a52_rmw_closure）；②key 无 ref 保持旧形态（旧 JSON 兼容）；③成功清理双形态（带/不带 ref）；④requeue 用被匹配记录自身 key | `tests/test_a52_rmw_closure`（8）· `test_g73_dlq` |
| S38 | **引擎调度 → worker → per-host 闸门**（G82 / A5-5） | `app/engine._start_worker(host_gate=…)` | `app/worker.CloneWorker.run()`（acquire 0.5s 超时循环查取消 / finally release） | ①闸门 None=不限流；②acquire 循环必须查 payload.flag（否则 cancel_all 失效）；③只在真正 acquire 后 release；④`_start_worker` 必须透传闸门（接线守卫） | `tests/test_a55_host_gate`（4） |
| S39 | **git 子进程 → 轮询取消 / 时间预算**（G82 / A5-3） | `git/service.run_git_ui`（100ms 步进轮询） | 主线程 deadline+cancelled 检查 / `budget` 每仓库总预算 | ①读线程的超时/取消分支只在**有输出行**时执行 —— 静默进程取消只能靠主线程轮询（C-1 本质）；②budget 经 settings→factory→engine→service 全链路（0=不限）；③`_kill_tree` taskkill 失败必须 `proc.kill()` 兜底 | `tests/test_a53_process_termination`（4，真实子进程） |
| S40 | **统计中心 → 后台聚合线程**（G82 / A5-6） | `ui/statistics_dialog._run_scorecard_async` | `_Aggregator(QThread)` → `finished_with` → `_on_scorecard_ready`（GUI 线程渲染） | ①worker 只 emit 不碰控件；②换线程前 wait+disconnect 旧线程（QThread 运行中析构=SIGSEGV 同型）；③closeEvent 等 3s；④emit 参数不得包多余 tuple（曾致槽内 KeyError 被兜底 except 吃掉） | `tests/test_g53_radar`（事件循环等待） |
| S41 | **设置字段 → 引擎参数（逐字段生效断言）**（v9.12.0 / C1-2） | `db/settings` + `ui/settings_network.py` + `ui/settings_actions.save_*` | `ui/engine_factory.build_sync_engine` → `SyncEngine(host_concurrency=…, time_budget=…)` | ①每个引擎消费字段要么在此映射并**有生效断言**，要么进显式白名单；②`0` 语义必须一路通到引擎（per-host 闸门 None / 预算 0）；③控件上限来自 `db/validators.int_range()` 单一真相；④运行中改值要作用到在跑引擎 | `tests/test_c1_wiring.TestSettingsNetworkWiring`（4）· `TestHostConcurrencyInjection`（3） |
| S42 | **并发策略：用户设置 ⟷ 自适应天花板**（v9.12.0 / C1-7） | `app/engine.set_concurrency(by_user=…)` | `_adapt_result`（内部减半/回升）/ `_restore_concurrency_state`（跨会话恢复） / `batch_start_limit`（流控派生） | ①`by_user=True` 同步 `_adapt_max/_adapt_current` 并立刻补投待发队列；②`by_user=False` 只动线程池、**不动天花板**（否则一次抖动永久压低并发）；③流控上限 = min(硬上限, 池上限)；④补投必须「补满到上限」而非每次一个 | `tests/test_c1_wiring.TestSetConcurrencyUpdatesAdaptMax`（3）· `TestBatchStartLimitDerived`（3）· `tests/test_g43_engine`（流控断言同步更新） |
| S43 | **引擎替换 → 定时器/信号收尾**（v9.12.0 / C1-6） | `app/engine.discard()` | `_progress_timer` / `_stuck_timer` / `_retry_timer` / `_stop_buffers()` | ①三个定时器与行合并窗口必须全停；②不调 `drain()`（会在 UI 槽里泵事件 → 重入）；③`waitForDone` 阻塞收敛防「GIL ⟷ QThreadPool」死锁；④停表失败必须留痕不得静默 | `tests/test_c1_wiring.TestDiscardStopsAllTimers` |
| S44 | **卡死识别 → 用户可处理**（v9.12.0 / C1-3） | `app/engine._check_stuck_tasks` / `cancel_stuck_tasks` | `ui/failure_panel` 的「疑似卡死」条 + 「取消这些卡死任务」 | ①无卡死任务时整行隐藏（不占位）；②点击必须真的调 `engine.cancel_stuck_tasks()`（AST 接线断言）；③**不得**静默改 MaxThreadCount（不超发并发）；④引擎日志必须指向该面板 | `tests/test_c1_wiring.TestStuckTaskUiEntry`（3）· `tests/test_g80_stuck_task`（7） |
| S45 | **批次收尾 → WAL 收缩**（v9.12.0 / C1-11） | `db/repo_db.wal_checkpoint(PASSIVE)` | `app/engine._maybe_checkpoint_wal()`（批次终态调用） | ①只在批次收尾调一次（不是每任务）；②失败只 warn、不得影响本批结果；③无 db/无该方法时安全跳过 | `tests/test_c1_wiring.TestWalCheckpointOnBatchFinish`（2） |
| S46 | **文档数字 → 实测度量**（v9.12.0 / C1-4/C1-5/C1-13） | `scripts/dev_metrics.py`（唯一度量口径） | `scripts/doc_drift_check.py`（6 类断言）· `tests/test_function_size_budget.py`（20 个 >100 行函数集合相等）· `tests/test_g79_repo_hygiene`（测试文件数） | ①模块行数表与实测差 ≤5；②超长函数集合相等（增删都红）；③测试文件数三处同源；④技能包数 = README 声称且每个有 SKILL.md；⑤每类断言必须有「改坏会红」的反向自检 | `tests/test_doc_drift_guard`（8）· `tests/test_function_size_budget`（4） |

| S47 | **批次信号 → 结论条三态**（Rev11 / V-09） | `ui/main_window._launch/_on_worker_result/_on_engine_finished` | `ui/batch_conclusion.BatchConclusionBar` | ①与 `batch_overview` 并存不合并（`test_g46_nav_batch` 精确文本断言不动）；②`note_result` 与表格共用同一份终态流（零引擎契约变更）；③`motion=False` 时零动效；④opacity effect 用完即释放 | `tests/test_rev11_w2.TestBatchConclusionBar`（8） |
| S48 | **表格列结构 → 全部消费方**（Rev11 / V-16） | `ui/progress_table`（6 列）+ `progress_rows.build_row_items` | 全部 `table.item(r, col)` 调用点 | ①耗时列只加**末尾**（index=5），0–4 索引零变化（`evidence/rev11-columns.json` 盘点）；②耗时口径唯一在 `result_labels.format_duration`（转发断言防两处真相）；③数据列 mono + 右对齐 | `tests/test_rev11_w2.TestDurationColumnWiring` · `TestFormatDuration` |
| S49 | **排序模式 ⟷ 拖拽可用性**（Rev11 / V-21，D-6） | `ui/sort_mode.apply_sort_mode` | `progress_table.btn_auto_sort` + `table.dragEnabled` | ①S1 UserRole 是唯一真相（变异测试：排序后 result 槽写到正确仓库行）；②S2 自动模式恒不可拖；③S3 切自动即弃手动序；④S4 运行中禁拖；⑤S5 不新增视觉位置推断 | `tests/test_rev11_w4.TestSortModeStateMachine`（5） |
| S50 | **窗口高度 → 工具行折叠**（Rev13 / R13-01/02，D-14） | `ui/layout.tools_fold_height(字号)` | `ui/download_layout.set_tools_row_folded()` → `main_window._apply_fold_and_min_heights()` | ①阈值随字号单调（580/600/620@1.0/1.3/1.6）；②折叠后四入口在「更多 ▸」菜单里同名可用（复用按钮文本/图标/槽，不写第二份定义）；③折叠态下常驻控件零裁切、折/展往返不累积误差；④**字号变化必须重新判定**（`_apply_font_scale` 末尾补布局重算）；⑤只压可滚动区（顶部滚动区 40 / 进度表 66），不压常驻按钮 | `tests/test_rev13_adapt.TestToolsFold`（6） |
| S52 | **窗口尺寸 → 断点档位（XS/S/M/L）**（Rev14 / R14-01） | `ui/layout.breakpoint_name(w, h)` | `main_window._apply_layout_mode()` → `_apply_wide_layout()` / `manage_panel.apply_column_budget()` | ①10 个实测锚点的档位表；②宽度递增档位单调不回退；③坏入参不抛异常；④`layout_mode()` 返回值不变（既有 5 处断言依赖）；⑤**L 档与 M 档必须有可测量差异**（行高 26→28），否则 `WIDE_WIDTH/HEIGHT` 又是死常量 | `tests/test_rev14_adapt.TestBreakpoints`（5）+ `TestWideBreakpointHasRealBehaviour`（1） |
| S53 | **屏幕增删 → 最小尺寸重算**（Rev14 / R14-02） | `ui/layout.resolve_screen(screens, name)` / `minimum_for_screen()` / `has_touchscreen()` | `main_window._wire_screen_watchers()` → `_on_screen_changed()`；`_serialize_geometry()` 追加 `@屏名` | ①按名字命中；②名字不存在时回落第一块屏并置 `fell_back`；③空屏幕列表不炸；④几何串带屏名可往返；⑤拔屏后回主屏且**留 WARN 文案**；⑥离屏平台不报触摸屏（离屏后端会伪造一个） | `tests/test_rev14_adapt.TestScreenResolution`（5）+ `TestGeometryRemembersScreen`（3） |
| S54 | **键盘焦点顺序**（Rev14 / R14-03） | `ui/focus_order.CHAINS`（属性名链，不持有控件引用） | `main_window._on_tab_activated()` / `cycle_tab_focus()`（F6） | ①链里每个名字在真实窗口上存在（打错一个只是少串一对，不报错）；②同页无重复；③下载页输入框排在主操作之前、开始按钮在进度表之前；④F6 三页循环且焦点落到新页第一个可操作控件 | `tests/test_rev14_keyboard`（8） |
| S55 | **无障碍命名**（Rev14 / R14-04） | `ui/a11y.MAIN_ACTIONS` + `effective_name()`（口径：accessibleName → text() → tooltip） | `main_window._apply_a11y_names()`（构建末尾）→ `autoname_inputs()` 读 buddy/相邻标签/tooltip | ①14 个主操作 100% 有名字与描述且不重名；②输入控件没有可见文本也必须推导出名字；③人工命名不被覆盖；④`scripts/a11y_audit.py` 棘轮只降不升（基线 `scripts/a11y_baseline.json`） | `tests/test_rev14_a11y`（8）+ `scripts/a11y_audit.py` |
| S56 | **截图 → 像素回归判定**（Rev14 / R14-19） | `scripts/pixel_diff.compare_images/compare_dirs`（容差 8、占比 0.5%） | `scripts/ui_screenshot_audit.py --compare <基线目录>` | ①完全相同的图通过；②**平移 2px 必须被抓到**（反向自检，阈值宽到发现不了等于没守）；③尺寸不同直接判失败（不按比例放过）；④基线有而本次没截到的图也算回归 | `tests/test_rev14_pixel`（4） |
| S51 | **窄窗 → 管理页列折叠**（Rev13 / R13-03） | `ui/layout.NARROW_WIDTH`（= WINDOW_MIN[0]） | `main_window._apply_layout_for_width()` → `manage_model.headerData()` | ①用真实模型列名判定（不再用不存在的 `QTableView.horizontalHeaderItem`）；②只折叠「大小/健康」，非次要列不许误隐；③宽窗必须全部恢复 | `tests/test_g57_responsive.TestNarrowFoldOnRealModel`（1）+ `TestWindowLayoutBand`（2） |
| S52 | **预览勾选 → 执行剔除**（Rev17 T3） | `ui/batch_preview_dialog.selected_rows()/unchecked_executable_urls()` | `download_tools.open_batch_preview` 确认后剔除未勾选行 → 输入区重写 → `launch()` | ①replace 默认不勾（破坏性排除）；②blocked/duplicate/invalid 不可勾；③全不选禁用按钮；④`selected_rows()` 与 plan 同源 | `tests/test_rev17_preview_selection`（6，含变异自检）+ `test_s11` 列号联动 |
| S53 | **release 元数据 → 资产匹配 → 断点续传下载**（Rev17 Batch C） | `app/release_fetch.latest_release_assets()`（API JSON→ReleaseAsset） | `release_fetch.pick_asset()`（OS/arch 正则+anti）→ `download_asset()`（.part+Range+206/416）→ CLI `--fetch-release` | ①anti 排除优先；②明确他平台排除、中性资产兜底；③206 偏移错位宁重下不拼接；④本地 OSError 不重试；⑤token 只发 github.com | `tests/test_rev17_release_fetch`（23，真 socket；含 API assets[].digest 解析）+ `test_g56_cli_json`（CLI 契约） |
| S54 | **MCP gcm://history**（Rev17 T5/T7） | `db/repo_db.recent_syncs()`（JOIN owner/repo） | `mcp_server._RESOURCES` + `_read_resource`（redact 出站）；`clone_batch(dry_run)` 附 `preview_id` | ①空库返回空数组不建文件（_EmptyDB 契约）；②JOIN 限 50 条；③preview_id 与 CLI 同语义 | `tests/test_g84_mcp_resources`（8，真 stdio 握手）+ `evidence/realcalls-rev17.json` |
> **编号说明（避免与并行会话撞号）**：并行会话产出的《下一步改进指南》（位于 `docs/plans/`）在其 §9B 建议了 S35–S42（定时队列 / 引擎参数契约 / 忙态令牌 / 错误动作 / 全文索引 / 事件持久化 / 契约 schema 导出 / 自更新校验），**那些都是未落地的规划**。本轮 S35/S36 是**已落地**的真实接缝，先占号。**2026-11-01 更正**：G82 已用掉 S37–S40（重试队列/闸门/子进程/统计线程），Rev7 的计划落地时请从 **S41** 起 —— 本表 S41–S46 即 v9.12.0（Rev7 C1 批）真实落地的六条接缝。

| S57 | **a11y 审计 → Qt 内部控件过滤**（Rev15 / R15-05） | `gcm/ui/a11y.is_qt_internal_widget()` | `scripts/a11y_audit.py`（审计计数）· `tests/test_rev14_a11y`（棘轮） | ①`QSpinBox` 内部 `QLineEdit`、`QLineEdit` 清除按钮、菜单栏扩展按钮不计入缺名；②裸 `QLineEdit` 必须计入（反向自检）；③脚本与守卫共用同一函数，不各写一份 | `tests/test_r15_a11y_truth`（4）· `tests/test_rev14_a11y`（9） |
| S58 | **健康检查 → 启动耗时口径**（Rev15 / R15-02） | `scripts/health_check._run_smoke()` 返回 `smoke_ms` | `scripts/bench_startup._read_exe_ms()`（只读 `smoke_ms`，缺字段返回 None） | ①`smoke_ms` 只覆盖启动到生成数据文件；②`elapsed_ms` 保留为总检查耗时，不混用；③旧台账缺 `smoke_ms` 时不再拿 `elapsed_ms` 冒充 | 真跑 `health_check --json evidence/health_rev15.json`（smoke_ms=1802）· `bench_startup`（exe_ms=1802） |
| S59 | **auto 主题 → 设置/主窗解析**（Rev15 / R15-09） | `gcm/ui/theme.resolve_theme_name()` | `ui/settings_panel._save_theme()` · `main_window._themed_qss()` / `_wire_theme_watcher()` | ①手动主题原样返回；②`auto` 按 Qt `colorScheme`/注册表解析；③保存后 `settings.theme` 仍是 auto；④`colorSchemeChanged` 只在 auto 时重刷 | `tests/test_r15_auto_theme`（4）· `tests/test_g36_ui`（自动主题 3 例） |
| S60 | **设置页工作区 → 比例持久化**（Rev15 / R15-03） | `ui/settings_workspace.SettingsWorkspace`（QSplitter） | `settings.ui_state["settings_split"]` → 下次 `apply_saved_sizes()` | ①首次 72/28；②拖动防抖 300ms 落盘；③损坏值夹回，不崩；④日志可折叠；⑤1024 设置区 ≥300px、日志 ≥80px | `tests/test_r15_settings_workspace`（7） |
| S61 | **窄窗设置导航 → 下拉替代**（Rev15 / R15-04） | `settings_workspace.build_settings_workspace()` | `main_window._apply_layout_mode()` → `set_compact_nav()` | ①<1000 列表隐藏、下拉可见；②≥1000 列表可见、下拉隐藏；③两者分组数一致；④下拉进 Tab 链 | 同上（7） |
| S62 | **管理页档位 → 列显隐**（Rev15 / R15-07） | `manage_table.ManageColumnMixin.COLUMN_SPECS` + `main_window._apply_layout_for_width()` | `QTableView.setColumnHidden()` | ①<1100 隐健康/大小；②≥1100 恢复；③日期/HEAD 窄窗下限保持可读；④列宽持久化不丢 | `tests/test_r15_manage_columns`（4）· `tests/test_rev14_feedback`（列宽 4） |
| S63 | **触屏 → 主操作 44px**（Rev15 / R15-08） | `palettes.TOKENS["control"]["touch"]` | `main_window._apply_wide_layout()` | ①触屏主操作 ≥44、行 34；②桌面仍 38/28；③离屏平台不误判触屏；④token 有生产消费点 | `tests/test_r15_touch`（2）· `tests/test_rev14_feedback`（token 守卫） |
| S64 | **失败弹窗 → 三段式对话框**（Rev18 B1 / U-18 收口） | `ui/error_dialog.show_error`（异常载荷）/ `show_error_message`（str 载荷，分类走 `app/errors.classify_error`） | `main_window.start_all`（mkdir）· `settings_actions.backup_database` / `migrate_data_dir_flow` · `local_repos_dialog._on_scan_failed` · `halfclone_actions.repair_halfcloned_row` | ①6 处迁移点真实触发断言 ErrorInfo 三段非空；②AST 守卫禁新增 `QMessageBox.critical/warning(<异常文本>)`（白名单 error_dialog 兜底，反向自检证明扫描器有效）；③确认类弹窗默认 No 语义不变（R15-06） | `tests/test_g85_error_dialog`（11）+ `test_local_dialog`（24）升级 1 例 |
| S65 | **单独 --diag → 双通道告警**（Rev18 B3-1 / known-issues #13） | `__main__._warn_diag_without_cli(flags)` | `main()` GUI 分支（CLI 分支不告警） | ①单独 --diag 必 applog WARN + stderr；②`--cli --diag` 不告警；③help 文案含「需配 --cli」防漂移；④文案走 tr()（zh/en 同步） | `tests/test_g85_diag_alone`（4）|
| S66 | **失败事实 → 投放决策**（Rev20 / R20-1~R20-3） | `app/adaptive.HostBackoffTable` + `SlowWorkerMonitor` | `app/engine._top_up_pending` / `_on_result` / `BATCH_FINISHED` | ①退避 host 的待发项保留在队尾且不投放，其他 host 照常；②退避到期或成功后自动恢复；③慢仓库发 `task_slow`（含 elapsed/median）；④批次终态带 `stop_reason` | `tests/test_r20_backoff_dispatch`（9）· `tests/test_adaptive` · `tests/test_g71_event_stream` |
| S67 | **队列时间窗 UI → SQLite → runner**（Rev20 / R20-4） | `ui/background_jobs_panel` 的编辑/删除按钮 | `db/queue_db.update_queue` / `delete_queue` → `app/queue_runner.due_queues` | ①非法 hhmm / on_missed 被拒且事务回滚；②编辑后 `list_queues()` 立即读到新窗；③删除默认 No 不执行、Yes 才删且写 oplog；④DELETE 幂等 | `tests/test_g80_queue`（+2）· `tests/test_g80_background_jobs`（+1） |
| S68 | **告警阈值控件 → 扫描消费**（Rev20 / R20-5） | `ui/settings_groups` 失败率 spinbox + `settings_panel._save_g53_fail_rate` | `db/settings.g53_alerts_fail_rate_pct` → `ui/startup_wiring._scan_repos` → `app/alerts.scan_alerts` | ①控件改动真实落盘；②消费方把值传给 scan_alerts；③30% 失败率在阈值 20 时触发告警；④设置项写入侧与消费侧同时接线 | `tests/test_g69_wiring_gaps` · `tests/test_g53_scorecards` |
| S69 | **队列 runner → 调度账本（幂等抢占）**（B1 / v9.24） | `app/queue_runner.tick`（window_slot → claim_slot → launch） | `db/queue_db.scheduled_runs`（schema **v9**，`(queue_id, slot_key)` 主键 + `INSERT OR IGNORE`）→ `set_slot_state`（claimed→done；失败保留槽位不重试） | ①同一「队列×窗口**实例**」任意 tick 只能启动一次（跨零点窗按开始日归属：07:00 补跑记昨夜窗口、周几按开始日算，R2 修正）；②启动失败保留槽位并计 error，本窗口不再重试（防 60s 重试风暴，MAJOR-3 定案）；③`on_missed=run_once` 受 6h 宽限约束（含跨零点窗在窗后当天补跑）；④`already_ran` 为窗口实例内 `[start,end)` 的 datetime 区间判定（凌晨跑过不挡今晚）；⑤迁移 v8→v9 幂等；⑥成功启动 run_id/state 真实落库 | `tests/test_b1_scheduler_ledger`（16）· `test_s06_queue_dedup` · `test_a14_queue_runner` · `test_g80_queue` |
| S70 | **第二启动 → 唤醒首实例 + 参数转发**（B2 / v9.24） | `app/instance_bus.WakeServer`（127.0.0.1 随机端口 + token）/ `request_wake` | `__main__` 锁失败分支（无 Qt）→ `MainWindow.wake_requested` 信号 → 输入区去重追加 | ①正确 token 才回调；②PID 已死/端口关闭/信息损坏一律降级 False（退回打印退出）；③bind 仅回环、消息限 64 KiB；④`--cli` 路径不受影响（锁之前分流）；⑤畸形请求（非 ASCII token / 非 JSON / 非 dict / 超长无换行）后监听线程仍存活、后续合法唤醒照常成功；⑥`instance.json` 的 pid 容器值按「信息损坏」降级而绝不上抛，缺失/null 视为未知 pid=0 | `tests/test_b2_instance_bus`（13）· `test_single_instance` · `test_g69_regressions`（引用环守卫） |
| S71 | **prune-untouched → 系统路径护栏**（B3 / v9.24） | `util/path_guard.deletion_refusal`（盘根/系统目录/home 及受保护子目录/UNC/相对路径） | `app/prune.execute_prune`（拒绝时**不删 DB 记录**，计 `skipped_dangerous`） | ①危险路径矩阵全拒（系统目录只匹配盘符根下一级；深层同名目录 `D:\work\boot\repo` 放行）；②普通克隆目录放行；③`prune` 模式不删目录不受影响；④护栏自身异常=保守拒绝 | `tests/test_b3_path_guard`（12）· `test_r01_prune` |
| S72 | **启动失败 → 恢复对话框（三动作）**（B4 / v9.24） | `ui/startup_recovery.run_recovery_dialog`（不读 settings/DB/主题） | `__main__` GUI 分支 try/except（失败 → error.log + 对话框 + 释放单实例锁） | ①信息收集/导出诊断包（redact 生效）/重置设置先备份为 `settings.corrupt-*`；②恢复路径仅 QtWidgets+stdlib；③恢复对话框异常不二次崩溃；④接线：`_build_gui_shell` 失败 → 对话框收到真实 traceback + 返回 1 + 单实例锁必释放 | `tests/test_b4_startup_recovery`（5）· `test_g85_diag_alone` |
| S73 | **仓库画像 → 编目出口**（B5 / v9.24） | `app/catalog.build_catalog`（零 LLM，只读 db.list_repos） | CLI `--export-catalog` → `write_catalog`（原子写 json+md）· MCP 资源 `gcm://catalog` | ①画像为空的仓标 `not_probed` 而非 unknown；②URL 凭据打码；③md 表格转义竖线、状态不用字符符号；④CLI/MCP 两出口与同一 build 同源；⑤CLI 以只读连接打开库（首次运行/旧库才可写建表一次） | `tests/test_b5_catalog`（8）· `test_g84_mcp_resources` · `test_g56_contract` |
| S74 | **超限登记 → 单一来源**（Rev21 P21-1） | `scripts/dev_metrics.ACCEPTED_OVERSIZED`（唯一事实源） | `tests/test_g79_repo_hygiene`（导入而非本地副本）+ `test_dev_metrics_registry_in_sync` | ①度量工具自报「一致=True」；②测试侧导入 scripts 单源；③删除集合项变异必红 | `tests/test_g79_repo_hygiene` · `test_doc_drift_guard` |
| S75 | **git 子进程 → Windows 长路径**（B3 / v9.26） | `_LONG_PATH_FLAG`（`-c core.longpaths=true`，只在工作树物化点：clone/降级链/submodule/merge/rebase/abort） | `gcm/git/service.py` 各命令构建 | ①clone 命令首位含该参数对；②真实 file:// 深路径仓库（>260 字符）裸 clone 必败、service 命令必成（Windows E2E，POSIX skip） | `tests/test_rev24_fixes` |
| S76 | **原生崩溃 → crash.log**（B1 / v9.26） | `exc_dump.install_faulthandler`（faulthandler，all_threads；不进诊断包——现场直写 fd 无法打码） | `__main__` GUI 入口与 error.log 并排安装 | ①访问违例子进程：crash.log 有 fatal 行与栈帧；②不安装的阴性对照不产生文件（非环境自带）；③幂等 | `tests/test_exc_dump.TestFaulthandler` |
| S77 | **MCP 客户端 → 结构化输出/版本协商**（B5 / v9.26） | `mcp_server._SUPPORTED_PROTOCOL_VERSIONS` / `_tool_result` / `outputSchema` | initialize 回声协商 · tools/call content+structuredContent 双写 · 未知方法 -32601 | ①支持版本回声、未知版本回最新；②structuredContent 过 outputSchema 且与 content 文本同源；③空库与真库 status 同形状；④tools/list 两次字节一致；⑤契约导出 `--check` 绿 | `tests/test_rev24_fixes.TestMcpB5` · `test_g56_mcp*` · `export_contract --check` |
| S78 | **app.log 格式 → 版本/线程字段**（7bo / v9.26） | `applog._ContextFilter` + 格式串 6 字段 | RotatingFileHandler formatter | 字段位置断言：级别/版本=包版本/线程名非空 | `tests/test_applog` |

---

## 2. Test Status（本轮真实结果）

### 2.1 门禁

| 项 | 命令 | 结果 | 时间 |
|----|------|------|------|
| ruff | `python -m ruff check gcm` | **All checks passed** | 2026-10-19 |
| mypy | `python -m mypy gcm` | **Success**（70 文件） | 2026-10-19 |
| 快集全量 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1316 · failures=0 · errors=0 · skipped=3 · 原生崩溃 0 · 覆盖 81%` | 2026-10-19（G71 后，Windows 门禁 81） |
| G71 定向 | `unittest tests.test_g71_event_stream` | `Ran 54 · OK`（事件总线/SSE/错误模型/原子写/诊断包/状态机/引擎发布） | 2026-10-19 |
| G71 引擎回归 | `unittest tests.test_engine tests.test_g43_engine` 等 | `Ran 71 · OK`（含真实 git 本地仓 E2E） | 2026-10-19 |
| G71 UI 回归 | `unittest tests.test_g70_ui_upgrade tests.test_progress_ui tests.test_onboarding tests.test_g46_tray_help tests.test_download_tools tests.test_g52_mainwindow_methods` | `Ran 85 · OK` | 2026-10-19 |
| G72 定向 | `unittest tests.test_g72_hardening` | `Ran 16 · OK`（日志打码/原子写/诊断包/jitter/SSE 续传/背压） | 2026-10-19 |
| G72 回归 | `unittest tests.test_g72_hardening tests.test_g71_event_stream tests.test_applog tests.test_redact tests.test_g52_retry_queue_extra` | `Ran 107 · OK` | 2026-10-19 |
| G72 快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1332 · failures=0 · errors=0 · skipped=3 · 覆盖 81%` | 2026-10-19（G72 后） |
| G73 定向 | `unittest tests.test_g73_dlq` | `Ran 3 · OK`（DLQ 字段/重新入队/面板切换） | 2026-10-20 |
| G73 快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1335 · failures=0 · errors=0 · skipped=3 · 覆盖 82%` | 2026-10-20（G73 后） |
| G74 定向 | `unittest tests.test_g74_ui_layout -v` | `Ran 14 · OK`（布局/主题/文案 14 项） | 2026-10-20（G74） |
| G74 截图审计 | `scripts/ui_screenshot_audit.py reports/ui-audit-final` | 38 张 PNG：4 主题 × 5 分辨率 + 页签 + 8 个对话框 | 2026-10-20（G74） |
| G74 快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1349 · failures=0 · errors=0 · skipped=3 · 覆盖 82%` | 2026-10-20（G74） |
| 连跑稳定性 | 同一命令 ×3 | `1115 / 1115 / 1122`，0 崩溃 | 2026-10-17（已移除 GC 安全网） |
| CI | GitHub Actions | 7/7 job success（run 39165009718）；发布后 flake 修复 run 39171656327 success | 2026-10-19 |
| 9.9.3 那轮快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1421 · 0 fail · 4 skip · 覆盖 82%` | 2026-10-23（审查整改轮） |
| 9.9.3 那轮定向 | 7 个相关模块 | `Ran 196 · OK`（2 skipped） | 2026-10-23（审查整改轮） |
| G75 收口快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1421 · failures=0 · errors=0 · skipped=4 · 覆盖 82%` | 2026-10-23（9.9.2 那轮） |
| CI（9.9.2 那轮） | GitHub Actions run `39905267408` | **7/7 job success**（3 OS + e2e-smoke + fast-smoke + slow + perf） | 2026-10-23 |
| G75 定向 | `unittest tests.test_g75_visual_system` | `Ran 46 · OK`（1 skipped：字体存在性按平台条件化） | 2026-10-23（G75 收口） |
| G75 慢集（Windows） | 10 个慢模块（真实 git E2E） | `Ran 129 · OK`（65.9s） | 2026-10-23（G75 收口） |
| G75 基准 | `scripts/bench_g70_ui.py` | 500 行 add 27.85ms/update 2.87ms/0 子控件；QSS 1.989→0.016ms；启动 101.93ms | 2026-10-23 |
| 契约实测 | CLI 4 种输入 + `--help` + MCP 未启用 | 退出码 0/1/2/2 · 0 · 3（与 `docs/agent-contract.md` 一致） | 2026-10-23 |
| flake 复核 | `test_g67_closure.TestShutdownClearsInProgress` ×10 | 10/10 OK | 2026-10-23 |
| 9.9.4 那轮快集 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 1429 · failures=0 · errors=0 · skipped=4 · 覆盖 82%` | 2026-10-23 |
| **CI（已恢复）** | GitHub Actions run `39922315053` on `7097209` | **7/7 job success**（slow/e2e-smoke/perf-baseline/test×3 OS/fast-smoke） | 2026-10-23T11:35:03Z |
| **G79 卫生守卫（红→绿）** | `unittest tests.test_g79_repo_hygiene` | 首跑 **FAILED (failures=4)**（38 PNG 入库 / cli.py+z.png / README 135≠137 / CLAUDE 113≠137）→ 修复后 **Ran 9 · OK** | 2026-10-24 |
| **G79 僵尸字段（红→绿）** | `unittest tests.test_g69_regressions.TestG69_18NoZombieSettingsFields` | 收紧口径后 **FAILED** 并精确点名 `['depth']` → 删除字段后 **Ran 2 · OK** | 2026-10-24 |
| G79 版本单源 + 打包同步 | `unittest tests.test_g66_patch.TestContractVersionSingleSource TestPackagingVersionSync` | `Ran 11 · OK`（9.10.0 已同步 spec filevers/prodvers/installer.iss/pyproject/agent-contract/README） | 2026-10-24 |

### 2.1.1 Rev15 本轮结果（2026-11-11）

| 项 | 命令 | 结果 |
|----|------|------|
| 快集全量 | `coverage run --source=gcm scripts/ci_run_fast.py` | `Ran 2220 · failures=0 · errors=0 · skipped=4 · 覆盖 81%` |
| Rev15 新守卫 | `unittest tests.test_r15_a11y_truth tests.test_r15_destructive_defaults tests.test_r15_auto_theme tests.test_r15_settings_workspace tests.test_r15_manage_columns tests.test_r15_touch` | `Ran 23 · OK` |
| a11y 审计 | `python scripts/a11y_audit.py` | `missing_total=0`（真实缺名 0） |
| 健康检查 | `python scripts/health_check.py --json evidence/health_rev15.json` | `smoke_ms=1802`；7 项 OK |
| 启动基准 | `python scripts/bench_startup.py` | `exe_ms=2303`；`total_ms=294.1` |
| 静态 | `ruff check gcm` / `mypy gcm` / `doc_drift_check` / `i18n_coverage` | 全绿 / Success / DRIFT 0 / I18N OK |

### 2.2 按接缝的覆盖状态

| 接缝 | 状态 | 说明 |
|------|------|------|
| S01 | ✅ 覆盖 | 7 种 URL 形态逐一断言 |
| S02 | ✅ 覆盖 | 含「父进程已带 `GIT_CONFIG_*`」污染场景 |
| S03 | ✅ 覆盖 | 并发写 + 跨进程锁对照组 |
| S04 | ✅ 覆盖 | 重投上下文复用有专项守卫 |
| S05 | ✅ 覆盖 | 控件的写侧与消费侧都断言 |
| S06 | ✅ 覆盖 | AST 扫描，注释/changelog 不算引用 |
| S07 | ✅ 覆盖 | 含「停止后零 emit」「销毁后 emit 不崩」 |
| S08 | ✅ 覆盖 | 40 并发只发 1 次；审计并发 30/30 稳定 |
| S09 | ⚠️ 部分 | 功能正确；高负载下 `TestShutdownClearsInProgress` 偶发（约 1/3 全量），单独跑稳定 |
| S33 附 | ⚠️ 部分 | Rev10 批次功能正确；全量快集下 `test_manage_ui` 偶发 1 例（2026-11-08 终验轮 1/3），单独跑 3 连全绿 —— 与 S09 同类：全量下 UI 模块资源竞争，非本轮回归。处置：登记，不掩盖。 |
| S10 | ✅ 覆盖 | 安装版路径由守卫断言 |
| S11 | ✅ 覆盖 | 退出码 / schema / 回环绑定 / 只读默认 |
| S12 | ⚠️ 部分 | 版本常量有静态守卫；**exe 构建与健康检查是人工步骤，不在 CI** |
| S13 | ✅ 覆盖 | — |
| S14 | ✅ 覆盖 | — |
| S31 | ✅ 覆盖 | **G74 UI 布局契约**：主操作区不在顶部滚动区内且 1024 可见；compact 隐藏快捷填充；管理页日期列定宽；设置导航短标题/无横向滚动；对话框继承主窗 QSS；统计内容可滚动；空校验标签不占位；数字框隐藏原生箭头；标签/复选框透明；仓库详情长路径省略。守卫 `tests/test_g74_ui_layout.py`（14）+ 截图审计脚本。 |
| S33 | ✅ 覆盖 | **Rev10 W2 稳定性批次**（2026-11-08）：S-01 applog 默认路径（`tests/test_s01_applog_default_path` 5，真机 app.log 落盘）· S-02 写事务回滚（`test_s02_write_txn` 5，SQLite 触发器注入）· S-03 迁移原子性（`test_s03_migration_atomic` 3，中途失败重跑自愈）· S-04 tag 口径统一（`test_s04_tag_parity` 5）· S-05 URL 语义解耦（`test_s05_url_semantics` 4）· S-06 定时队列去重（`test_s06_queue_dedup` 3）· S-07 会话清单 _rmw（`test_s07_rmw` 4 + AST 守卫）· S-08 批量提交（`test_s08_batch_results` 4）· S-09 看门狗 TTL（`test_g52_watchdog` +2）· S-10 错误分类（`test_s10_error_classify` 7）。 |
| S34 | ✅ 覆盖 | **Rev10 功能补齐**（2026-11-08）：G-01/G-02 git 命令环形缓冲 + 查看对话框（`test_s11_command_log_and_preview` 8，打码边界含凭据）· P-02 预览差异表（同文件，与 CLI/MCP 同源 plan_batch）· R-01 prune 三态（`test_r01_prune` 9 例矩阵 + 4 守卫例，protected 反向自检；CLI --yes 闸 + --dry-run 降级）。 |
| S32 | ✅ 覆盖 | **G76 接线收口**：6 个只读不写的设置字段 + 扫描进度 + sha256 提示 + 数据目录入口 + 死信号全部补上写入侧；每条都断言「值变化 + 重读 settings.json + 消费方存在」。 |

### 2.3 未覆盖 / 无法自动化

| 项 | 原因 | 补偿 |
|----|------|------|
| 真实 GUI 交互（点击/拖拽/托盘） | offscreen 无法模拟真实输入 | 用 `isVisible()/isEnabled()` 断言 + 真机冒烟（`docs/RELEASE_CHECKLIST.md` §2） |
| 真实网络克隆全平台 | 外部依赖不稳定 | 本地裸仓 E2E + 少量真实远端（慢集） |
| 打包产物启动 | 需 PyInstaller（约 10min） | `scripts/health_check.py` 人工跑，结果写 `evidence/` |
| 付费外部 API | `paid_api_real_call = false` | 全部 mock（success/timeout/rate_limit/malformed/retry_exhausted） |

---

## 3. 维护规则

1. **新接缝必须登记**：两个模块第一次通过新契约通信时，加一行 + 至少一个守卫用例。
2. **改契约必须回填**：本表与 `docs/agent-contract.md` 同一次提交更新。
3. **结果只写真实运行值**：没跑就写「未运行」，不搬运历史数字。
4. **偶发失败不隐藏**：标 ⚠️ + 频率 + 是否单独稳定；不得用重试或 skip 掩盖。
