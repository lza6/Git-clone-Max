---
topic: change-index
updated: 2026-12-17
owner: memory-keeper
---
# 变更索引（change-index）

> 「改这块之前先看这里」。按模块记录最近一次重要变更与连带影响。


| `gcm/app/mirrors.py` | **`DEFAULT_GITHUB_MIRRORS` 永久清空**（内置国内镜像移除） | v9.12.1 | 默认直连；`mirror_use_presets` 已失效；**用户自定义 `mirror_prefix` 仍生效**；有凭据/全局认证头仍禁用镜像 |
| `gcm/ui/download_layout.py` | **清单行搬出滚动区**（`build_task_list_row`）+ 动作区纵向策略钉 Fixed | v9.12.1 | 主操作区从 2 行变 3 行；`download_top_scroll` 最小高随窗口变化（180/120/64）；改这块必须跑 `test_ui_compact_visibility` |
| `gcm/i18n/{zh,en}.py` | 各 +72 键（英文已翻译） | v9.12.1 | 新增 `tr("字面量")` 时跑 `python scripts/i18n_coverage.py` 确认 I18N OK，否则英文模式回退中文 |
| `scripts/i18n_coverage.py` | **新增**：i18n 三条断言 | v9.12.1 | 与 `scripts/doc_drift_check.py` 并列，属 DoD 的一部分 |
| `tests/test_ui_compact_visibility.py` | **新增**：主操作区 9 尺寸零裁切 + 变异自检 | v9.12.1 | 新增主操作按钮要加进 `_MAIN_ACTION_WIDGETS` |
| 模块 | 最近变更 | 版本 | 连带影响 |
|------|---------|------|---------|
| `gcm/ui/startup_wiring.py` | **新增（Rev17 T4）**：`__init__` 的看门狗/告警/报表/队列/凭据提示/自动更新定时器/启动耗时七段搬到这里；`__init__` 269→185 行 | v9.20.0 | 改启动期后台装配改这里；告警接线守卫在 `test_g69_regressions.TestG69_18WiringClosure.test_alerts_callback_wired`（读本文件）；**搬移教训**：`_fmt_dt` 是 main_window 模块级函数，本文件要用 `time.strftime` |
| `gcm/app/release_fetch.py` | **新增（Rev17 Batch C）**：release 附件下载（eget 匹配 + web-crawler 续传语义）+ CLI `--fetch-release` | v9.20.0 | 断点续传四路分支语义（206 偏移校验/200 重下/416 收尾/OSError 不重试）在 docstring；改它必跑 `test_rev17_release_fetch`（17 例真 socket）；except 预算已登记 test_g80_hygiene |
| `gcm/ui/batch_preview_dialog.py` | **T3 勾选执行**：checkbox 列、replace 默认不选、全不选禁用、`selected_rows()`/`unchecked_executable_urls()`；动作列 0→1 | v9.20.0 | 老的按列读单元格的测试要跟着列号走（test_s11 已改）；`download_tools.open_batch_preview` 负责剔除未勾选行 |
| `gcm/mcp_server.py` | **T5 新增 `gcm://history` 资源** + history 元数据走 tr()；`repo_db.recent_syncs()` JOIN 供数据 | v9.20.0 | 资源清单改动要同步 agent-contract §4.2 与 `test_g84_mcp_resources`（真 stdio 握手） |
| `gcm/app/release_fetch.py` | **四轨复审修复**：except 顺序（网络 tuple 提前，OSError 兜底后置）+ `_SafeRedirect` 跨 host 剥 Authorization + RemoteDisconnected 入重试 tuple | v9.20.0 | 改下载链路必跑 `test_rev17_release_fetch`（20 例，含 AST 顺序守卫/302 剥离单元/重试行为级）；**教训：URLError 系 OSError 子类，except OSError 兜底必须放最后** |
| `gcm/ui/download_tools.py` | **预览勾选契约闭环**：accept 后同链 start_all() + WA_DeleteOnClose；「已跳过（预览未勾选）：{n} 个」播报 | v9.20.0 | test_s11 列号联动；对话框 C++ 侧随 close 释放 |
| `gcm/app/engine.py` | **C1 批 7 处**：删 `_host_concurrency=4` 硬编码；`discard()` 停全定时器；`set_concurrency(by_user=)` 同步天花板并补满待发队列；新增 `batch_start_limit()/_top_up_pending()/_running_count()`；并发记忆恢复不再被 retry_queue 短路；删死常量 `_FLUSH_INTERVAL`；批次收尾 `_maybe_checkpoint_wal()` | v9.12.0 | ①改并发语义前先看 `set_concurrency` docstring（`by_user` 两种语义）；②`_running` 必须与 `_on_worker_done` 严格配对，否则补投停摆/超发；③流控上限现由池上限派生（并发 3 时首批只 3 个） |
| `gcm/ui/settings_network.py` | **新增**：`host_concurrency` + `time_budget_min` 两行设置（含 0=不限 的说明与提示行） | v9.12.0 | `settings_groups.py` 已 786 行贴 800 上限 → **再加设置项请继续落新模块**；控件上限来自 `db/validators.int_range()` |
| `gcm/ui/statistics_dialog.py` | **Rev22 崩溃修复**：`_shutdown_agg_thread` / `_run_scorecard_async` 先 `sip.isdeleted` 再碰 wrapper；`wait()` 去上限 | v9.24.1 | 0xC0000409（wrapper 被 deleteLater 删后 `isRunning()` 抛 RuntimeError）；改线程生命周期必跑 `test_rev22_fixes` + `test_g43_stats_slow` |
| `gcm/ui/download_layout.py` | **Rev22**：`历史 ▾` → `历史`（U+25BE 雅黑无字形 tofu） | v9.24.1 | 按钮尺寸不变；字形守卫 `test_rev22_fixes` 扫 gcm 非 docstring 常量禁 Geometric Shapes 三角 |
| `gcm/i18n/{zh,en}.py` | **Rev22**：+4 键（作者/仓库、上次同步、HEAD、历史），删孤儿 `历史 ▾` | v9.24.1 | `manage_model._HEADERS` 的 `tr(变量)` 是 i18n 守卫声明的盲区，`test_rev22_fixes` 专门钉列头键；新增 `tr(变量)` 模式务必手查字典 |
| `gcm/ui/sparkline.py` | **Rev22**：主题兜底改中性灰，删 `#4cc2ff` 品牌色第二来源 | v9.24.1 | 正常路径 `pal["accent"]`（四主题键集合有守卫）；`test_c6_sparkline` |
| `packaging/winget/` | **Rev22**：按 v9.24.0 产物重生成（sha256 漂移） | v9.24.1 | **每次发版构建产物后必须重跑** `gen_winget_manifest.py --out`，否则快集 `test_g80_winget_manifest` 红 |
| `gcm/db/validators.py` | `_INT_RANGES` 增 `host_concurrency(0..32)` / `time_budget_min(0..720)` | v9.12.0 | UI `setRange` 与后端钳制自动同源；新增字段若忘登记，UI 用 `int_range()` 会 KeyError（故意的） |
| `gcm/ui/failure_panel.py` | **新增「疑似卡死任务」条** + `btn_cancel_stuck`（`cancel_stuck_tasks` 首个生产调用点） | v9.12.0 | 面板可独立构造（owner=None）→ 所有取引擎的地方都要 hasattr 兜底 |
| `scripts/doc_drift_check.py` / `scripts/dev_metrics.py` | **新增**：文档数字漂移守卫 + 唯一度量口径 | v9.12.0 | 改模块行数/超长函数/测试文件数/技能包数/版本 → 必须同步文档，否则 `DRIFT n`；`dev_metrics --json` 是守卫与 CI 的公共入口 |
| `tests/test_function_size_budget.py` | **新增**：>100 行函数集合相等（基线 20） | v9.12.0 | 新增超长函数或拆分现有超长函数 → 必须同步本表与 `CLAUDE.md` §6 |
| `.github/workflows/ci.yml` | Lint/Type 步骤改 `pip install -r requirements-build.txt`（不再裸装 ruff/mypy） | v9.12.0 | 升级 ruff/mypy 要改 `requirements-build.txt`，改了一处三平台同时生效 |
| `requirements.txt` | `PyQt6>=6.6` → `PyQt6==6.11.0` | v9.12.0 | 与 CI 单一真相（`TestDependencyPinning` 断言两处版本一致） |
| `gcm/db/settings.py` | **删除 `depth` 字段**（唯一零读取的僵尸配置） | v9.10.0 | 落盘少一键；旧 `settings.json` 含 `depth` 由 `_DEFAULTS` 过滤静默忽略（有单测）。**新增字段必须同时有读取侧**，否则僵尸守卫红 |
| `tests/test_g69_regressions.py` | **收紧 `TestG69_18NoZombieSettingsFields` 口径**：只认「settings 对象属性 + getattr/setattr/_save_field 字符串键」 | v9.10.0 | 同名局部变量不再能让字段蒙混过关；以后加字段若只用局部变量名「引用」会红 |
| `tests/test_g79_repo_hygiene.py` | **新增（9 项）**：截图不许入库 / 根目录白名单 / 超 800 行集合相等 / 文档测试文件数 | v9.10.0 | 新增根目录文件或新增超限模块会红，需先登记理由 |
| `.gitignore` | 补 `reports/ui-audit-final/` | v9.10.0 | 三批截图目录现已一致忽略；截图只用 `ui_screenshot_audit.py` 重建 |
| `gcm/ui/main_window.py` | 引用环修复（绑定方法替代 lambda）、输入区实时校验条、审计/清单入口、**Star 导入按钮/信号/槽、crypto_warning 启动日志** | v9.4.2–v9.4.7 | 若再加 `lambda` 捕获 self，会重新成环（有守卫）；Star 拉取必须走 worker 线程 |
| `gcm/ui/manage_model.py` | **`is_visible` / `stale_days` / 过期颜色角色 / 可见性缓存** | v9.4.7 | `data()` 会为过期行返回 Background/ForegroundRole |
| `gcm/ui/manage_panel.py` | **搜索框 + `setRowHidden` + 收藏/黑名单右键菜单** | v9.4.7 | 过滤用源行号（未接排序代理）；刷新后自动重放过滤 |
| `gcm/ui/settings_panel.py` | **安装日志高亮器 + `_apply_alert_config`** | v9.4.7 | 告警间隔/IM 保存后即时推送给扫描器 |
| `gcm/app/alerts.py` | **`AlertScanner.reconfigure()`** | v9.4.7 | 循环每轮重读 `_interval`，新间隔下一轮生效 |
| `gcm/app/mirrors.py` / `mirror_probe.py` | **新增：镜像候选归一 + `git ls-remote` 探测** | v9.5.0 | 不要用 HTTP HEAD 判断可用性；有凭据禁止走镜像 |
| `gcm/git/service.py` | **克隆前探测择优、失败回退源站；更新失败在镜像/源站间切换** | v9.5.0 | `_mirror_url` 默认不含预设（兼容旧行为）；完整链路走 `_resolve_clone_url` |
| `gcm/ui/settings_groups.py` | 镜像行拆为 `_network_rows_mirror` + 两个开关 + 测速按钮 + 探测超时 | v9.5.0/v9.6.0 | `mirror_prefix` 值可为 str 或 list |
| `gcm/git/service.py` | **认证头 URL 作用域；镜像 origin 规范化；回退探测/retries=0/unshallow 重放** | v9.6.0 | 全局 `http.*extraHeader` 会禁用镜像 |
| `gcm/ui/radar_chart.py` | 新增 6 维雷达图（纯 Qt） | v9.6.0 | 颜色走 `current_palette()` |
| `gcm/app/engine.py` | **shutdown 断信号 + waitForDone(8000)** | v9.6.0 | 关闭时最多多等 8s，避免退出崩溃 |
| `gcm/cli.py` | 等待改轮询 processEvents；新增 `--no-mirror` | v9.6.0 | 不再依赖 QEventLoop.exec |
| `gcm/app/worker.py` | **`on_line` 真正接到 service** | v9.4.7 | git 输出按仓库 index 归属，不再全记到 0 |
| `gcm/ui/{failure,manage,progress,settings}_panel.py` | `owner` 改 **weakref 属性** | v9.4.2 | 不可再写 `self.owner = x`（只读 property） |
| `gcm/ui/checklist.py` | 新增（引导清单） | v9.4.3 | 文案走 `tr()`；键需在 zh/en 同时存在 |
| `gcm/ui/theme.py` | `maybe_validate_url` 改用 `parse_any_repo_url`（原只认 GitHub） | v9.4.4 | 校验语义支持 6 类平台 |
| `gcm/app/notify.py` | 幂等 + 审计台账 + 重试；指纹纳入 URL；审计加写锁 | v9.4.2/v9.4.6 | `maybe_notify` 新增 `data_dir` 参数 |
| `gcm/app/clipboard_watcher.py` | 绑定方法用 `WeakMethod` | v9.4.2 | 普通函数仍走强引用分支 |
| `gcm/app/url_lib.py` | `parse_urls` 跳过 `#` 注释 | v9.4.5 | 与输入区校验条语义一致 |
| `gcm/db/settings.py` | 新增 `checklist_done` / `checklist_prompted`；删除 3 个僵尸字段 | v9.4.3–v9.4.5 | `_DEFAULTS` 自动派生，旧 JSON 兼容 |
| `gcm/mcp_server.py` | stdout/stderr 强制 UTF-8；工具异常转 JSON-RPC 错误 | v9.4.0 | 非 UTF-8 控制台不再崩 |
| `scripts/ci_run_fast.py` | 逐模块落痕 + 失败点名 + faulthandler；**移除 gc.disable** | v9.4.0–v9.4.5 | 改测试面/覆盖率时先读它 |
| `.github/workflows/ci.yml` | `perf-baseline` job；覆盖率摘要步骤加 continue-on-error | v9.4.0 | 硬件敏感用例由独立 job 承接 |
| `gcm/ui/theme.py` | **语义色 on_accent/border_strong/success；QSS 缓存；字号派生；高亮器动态取色** | v9.7.0 | 改 token 会牵动全部 QSS；对比度测试在 `test_g70_ui_upgrade` |
| `gcm/ui/progress_table.py` | **进度 delegate 拆分到 `progress_delegate.py`；250ms 合批；内存字典；批量关排序** | v9.7.0 | 进度不逐行 `setData`；engine index 经列 0 `UserRole+1` 反查；过滤推迟到 `end_bulk` |
| `gcm/ui/layout.py` | 新增断点/夹取/对话框适配纯函数 | v9.7.0 | 修改窗口最小值先看 `test_g70_ui_upgrade.TestWindowMinimum` |
| `gcm/ui/main_window.py` | **顶部可滚动区、页签记忆/快捷键、设置导航、管理页延迟加载、`_rehighlight_log`** | v9.7.0 | 管理页首次激活才加载仓库；新增 UI 逻辑仍应落独立模块 |
| `gcm/db/repo_db.py` | **`list_repos_page` + `readonly=True` 只读快路径** | v9.7.0 | 只读连接会探测 `favorite` 列，旧库回退可写迁移 |
| `gcm/http_api.py` | `/api/repos` 分页 + 只读连接 + 通用 500 错误 | v9.7.0 | 返回 `count/total/limit/offset/truncated`；契约见 `docs/agent-contract.md` |
| `gcm/app/event_bus.py` | **新增：有界环形缓冲 + 回放/类型过滤 + 出站 redact + 慢订阅者丢最旧** | v9.8.0 | 发布永不阻塞/抛；SSE/诊断包共用一个进程级单例；`reset_event_bus()` 仅测试用 |
| `gcm/app/errors.py` | **新增：三段式错误分类 + retryable 判定（唯一判据）** | v9.8.0 | 改分类/文案只改这里；429/5xx 可重试，401/403/404/磁盘满/平台限制不可 |
| `gcm/app/batch_state.py` | **新增：批次状态机（终态不可回退 + 幂等计数）** | v9.8.0 | `invalid_transitions` 可观测；引擎 `_batch_counts` 由它派生 |
| `gcm/app/retry_queue.py` | **`record_failure_ex`/`retry_now`/`remove`/`snapshot`/`stats`；修复 path=None 纯内存丢失** | v9.8.0 | 旧 `record_failure()->bool` 保留；记录新增 category/code/title/cause/action/state |
| `gcm/app/diag_bundle.py` | 新增诊断 zip（报告+事件+日志尾部，全部 redact） | v9.8.0 | 明确不含 settings/DB/仓库内容；zip 原子落盘 |
| `gcm/util/atomic_io.py` | **新增 `write_text_atomic`（唯一 tmp + fsync + 目录 fsync + 退避）** | v9.8.0 | progress/history/lists/concurrency_state 全部接入；不要再自拼 `*.json.tmp` |
| `gcm/http_api.py` | **`GET /api/events` SSE + `/api/events/snapshot`；事件端点不打开 DB** | v9.8.0 | HTTP/1.0 + `Connection: close`；只允许回环；heartbeat/replay/types 有界校验 |
| `gcm/app/engine.py` | **EventBus 发布 + BatchState 记账 + `run_due_retries()`** | v9.8.0 | 事件字段是 agent 契约；改字段同步 `docs/agent-contract.md` |
| `gcm/ui/retry_panel.py` | 新增重试队列面板（立即重试/移除/全部/清空） | v9.8.0 | 队列可为 explicit/engine/读盘三源；`retry_now` 后调 `run_due_retries()` |
| `gcm/ui/engine_factory.py` | 新增引擎参数映射（从 `_launch` 抽出） | v9.8.0 | 新设置项必须在这里接线，否则「用户改了没用」 |
| `gcm/ui/typography.py` | **G75 新增：三字族 + 七级字号阶梯 + `type_font`/`apply_type`** | v9.9.0 | QSS 无 `letter-spacing`，字距只能经 QFont；`type_font` 被 `progress_delegate`/`status_pill` 直接用于 QPainter |
| `gcm/ui/palettes.py` | **G75 新增：四套色板 + cta/on_cta/glow token + 强调色深/浅成对** | v9.9.0 | 四主题键集合必须一致；改色先跑 `test_g75_visual_system.TestPaletteContrast`（正文≥4.5、hc≥7、语义色≥4.5） |
| `gcm/ui/qss_build.py` | **G75 新增：QSS 拼装（含 reduced-motion 分支与渐变底）** | v9.9.0 | `motion=False` 必须整块去掉 hover/pressed（不是改同色）；`test_g46_theme.test_motion_off_differs` |
| `gcm/ui/theme.py` | **G75：598→314 行薄壳 + 主题/强调色状态（`apply_accent_preset`）** | v9.9.0 | `current_palette()` 必须反映强调色预设，否则自绘与 QSS 分叉；22 个再导出符号一个都不能少 |
| `gcm/ui/status_strip.py` | **G75 新增：贴顶仪表齿条（并发/活跃/成功/失败/用时）** | v9.9.0 | 平台无关纯逻辑 `format_elapsed/format_count/format_metrics` 有单测；空闲不得启动 QTimer |
| `gcm/ui/status_pill.py` | **G75 新增：状态形状编码 + pill delegate** | v9.9.0 | 只绘制、不改 item 文本/UserRole（`test_g74_ui_layout` 断言状态文本保持纯文本） |
| `gcm/ui/batch_overview.py` | **G75 新增：批次完成度条（从 progress_table 抽出）** | v9.9.0 | 与齿条职责分离：本批次完成度 vs 进程运行态；`batch_total_lbl` 文本被测试与托盘复用 |
| `gcm/ui/result_labels.py` | **G75 新增：状态/动作文案唯一来源（走 tr）** | v9.9.0 | 新增状态/动作先改这里，再补 zh/en 键 |
| `gcm/ui/download_layout.py` | 新增下载页顶部控件构建（从 `_build_download_tab` 抽出） | v9.8.0 | 控件仍挂在 MainWindow；改控件名会破坏测试/兼容引用 |
| `gcm/git/service.py` | **`_update` 337→105：拆出 `_update_bare_mirror`/`_fetch_remote`/`_merge_remote`** | v9.8.0 | 镜像回退语义逐行保留；改这块先跑 `test_g58_mirror_failover` |
| `gcm/ui/event_panel.py` | 新增事件流查看器（类型过滤/自动刷新/复制 JSON） | v9.8.0 | 默认隐藏 task_progress；读取 EventBus 快照 |
| `gcm/db/settings.py` / `ui/settings_groups.py` / `ui/settings_panel.py` / `ui/main_window.py` | **`local_api_enabled` / `local_api_port` + GUI 进程内托管本地 API** | v9.8.0 | 默认关、仅回环；改端口先起新服再停旧服；关窗/关闭开关 `wait=True` 释放端口 |
| `gcm/ui/download_layout.py` | **G74：主操作区移出顶部滚动区；快捷填充横向滚动；占位 3 行；空校验标签隐藏** | v9.8.3 | `btn_start/btn_cancel/btn_diag_bundle` 不能放回 `download_top_scroll`；守卫 `test_g74_ui_layout` |
| `gcm/ui/theme.py` | **G74：QLabel/QCheckBox/QRadioButton 透明；QSplitter handle 细分隔线；SpinBox 箭头零宽兜底** | v9.8.3 | 全局透明规则；需要标签底色时必须显式覆盖；QSS 校验白名单已加 QRadioButton |
| `gcm/ui/manage_panel.py` | **G74：工具栏三行；时间/HEAD/历史/健康/大小列 Fixed（时间 150px）** | v9.8.3 | 时间列 <150 会把日期中间省略成乱码；`test_g74_ui_layout` 有断言 |
| `gcm/ui/retry_panel.py` | **G74：原因列只放 title+action，三段进 tooltip；DLQ 记录补分类** | v9.8.3 | 改单元格文案先跑 `test_g74_ui_layout.TestG74PolishRegressions` |
| `gcm/ui/statistics_dialog.py` / `ui/radar_chart.py` | **G74：雷达/评分卡上移到概览后；内容 QScrollArea；雷达 min 320×280** | v9.8.3 | 首屏必须完整显示雷达；不要移回趋势图之后 |
| `gcm/ui/settings_groups.py` | **G74：启动组 2 列网格；设置页 QSpinBox 统一 NoButtons** | v9.8.3 | 新设置分组若用 QSpinBox，`build_settings_ui` 末尾统一处理 |
| `gcm/ui/onboarding.py` / `ui/checklist.py` / `ui/repo_detail_dialog.py` | **G74：向导提示/去 emoji；清单关闭中文化；详情长路径省略+tooltip** | v9.8.3 | 新文案必须同时进 zh/en |
| `scripts/ui_screenshot_audit.py` | **G74：离屏截图审计（38 张：4 主题×5 分辨率+页签+8 对话框）** | v9.8.3 | 先建 QApplication 再注册字体；用 `QTest.qWait` 真实等待；诊断内容用 `__version__` |

## G75/G76（2026-10-23）改这块前先看

| 你改的是 | 连带影响 |
|---|---|
| 任何颜色字面量 | 只允许出现在 `gcm/ui/palettes.py`；自绘控件/日志高亮/托盘图标都读 `theme.current_palette()`（含强调色预设），否则又会出现「QSS 一套、自绘另一套」 |
| 字号 / 字族 | 只允许 `gcm/ui/typography.py`（`TYPE_SCALE`）；QSS 走 `qss_build`，QFont 路径走 `type_font`/`apply_type`（QSS 无 `letter-spacing`） |
| QSS 字符串 | 只在 `gcm/ui/qss_build.py`；新增选择器要过 `qss_validate` 白名单；`motion=False` 必须无 hover/pressed 块 |
| 状态文案 / 颜色 | 文案→`result_labels`（走 `tr`）；颜色/形状→`status_pill.color_for/shape_for`；**不要**再用 ✓✕⚠ 字符（缺字形=tofu） |
| 顶栏读数 | `status_strip`（进程运行态）与 `batch_overview`（本批次完成度）职责分离（D23），合并前先读决策 |
| 设置页字段 | 写入侧集中在 `settings_actions.SettingsWiring`（面板/分组模块都逼近 800 行）；新增字段必须同时有 `EXPECTED_WIDGETS` 条目与 `test_g76_wiring` 式「改值→重读 JSON」断言 |
| 克隆后钩子 / 数据目录迁移 | 属「执行任意命令 / 不可逆」面：必须二次确认、默认 No、无可见窗口不弹模态、拒绝在跑任务 |
| 更新检查 | 信号 `update_checked` 保持 4 参数（既有守卫按 4 参断言）；SHA256 走实例属性回传 |

## G77（2026-10-23）主窗再拆一块

| 你改的是 | 连带影响 |
|---|---|
| 更新检查（`check_update_now` / `_on_update_checked` / `_check_update_silent`） | 实现在 `gcm/ui/update_flow.py`；`main_window` 只留同名薄方法转调（测试直接调这些名字，改名会静默丢覆盖） |
| 弹窗打桩 | 仍只 patch `gcm.ui.main_window.QMessageBox` —— `update_flow._msgbox()` 运行期去那里取名字，换成自己 import 会让所有既有补丁失效（表现为测试挂死在真模态） |
| 「检查更新不得在 GUI 线程跑网络」守卫 | `tests/test_g66_patch` 的 AST 用例同时扫 `main_window` 与 `update_flow`，并断言实现里真的 `threading.Thread(...).start()`；搬迁实现时必须同步改这个用例，否则它退化成空断言 |
| `gcm/ui/main_window.py::_apply_layout_mode` | 紧凑模式（高<820px）**只收起 chip 滚动区**，保留 `quick_label` 与 `btn_edit_quick` | v9.10.2（G79b） | 改动隐藏清单后必须重渲染 1024×768 截图目检；守卫在 `test_g78_quick_scroll`（4 条不变量） |
| `gcm/ui/download_layout.py::btn_edit_quick` | 设 `QSizePolicy.Fixed`，防止隐藏滚动区后继承伸缩空间被拉成通栏 | v9.10.2（G79b） | 同上 |
| `tests/test_extra.py::TestUpdaterExtra` | 版本类断言统一按真实 `__version__` / `_newer_tag()` 动态构造 | v9.10.2（G79b） | 任何写死版本号的断言都会在下个 minor 版炸一次 |


| `gcm/ui/main_window.py` | **G83 自适应自动更新间隔接线**（_current_auto_update_minutes/_note_batch_change；结果槽记录变更、批次结束退避重排） | v9.17.0 | 连带 `gcm/app/adaptive_interval.py`；改 `_on_engine_finished`/`_on_worker_result` 必跑 `tests.test_g83_adaptive_wiring`（引用环敏感区） |
| `gcm/app/adaptive_interval.py` | **新增**：NewsNow 式动态抓取间隔纯函数（1.5× 退避封顶 4×） | v9.17.0 | 唯一消费点 main_window；None=无历史 ≠ 0=有变更 |
| `gcm/app/alerts.py` | G83 删除死参数 `global_fail_rate_pct` | v9.17.0 | 无调用方受影响（vulture 确认）；连带 `tests.test_g53_*` |
| `scripts/zero_assert_scan.py` | **新增**：零断言测试 AST 扫描（源自 `_gcm_audit`）+ 守卫 `tests/test_g83_zero_assert.py` | v9.17.0 | 新测试文件若零断言会被拦 |
| `scripts/memory_check.py` | **新增**：`.agent/memory/` 治理校验（frontmatter/180 天过期/路径有效性） | v9.17.0 | 改记忆文件必须带 topic/updated/owner frontmatter |
| `docs/agent-contract.md` | 新增 §10 工具风险分级与治理（Tier/隔离区词汇） | v9.17.0 | 纯文档；`test_g80_contract` 若锁章节结构需同步 |

## Rev20（v9.22.0，2026-11-24）
| 文件/模块 | 变化 | 版本 | 连带影响 |
|---|---|---|---|
| `gcm/app/engine.py` | `_top_up_pending` 消费 host backoff；`_on_result` 发 TASK_SLOW；`BATCH_FINISHED.stop_reason` | 9.22.0 | 改补投/事件负载必跑 `test_r20_backoff_dispatch` + g43/g52/g71 |
| `gcm/app/event_bus.py` | `EventType.TASK_SLOW` 加入 ALL | 9.22.0 | SSE/事件面板自动可见；契约文档同步 |
| `gcm/db/queue_db.py` | `update_queue`/`delete_queue` + 单事务 helper | 9.22.0 | 校验非法 hhmm/on_missed；DELETE 幂等 |
| `gcm/ui/background_jobs_panel.py` | 队列行渲染 + 编辑时间窗/删除按钮 + oplog | 9.22.0 | 按钮依赖选中队列行；无队列时给提示 |
| `gcm/db/settings.py` 等 | `g53_alerts_fail_rate_pct` 设置页→scan_alerts | 9.22.0 | 写入侧与消费侧同时接线 |
| `gcm/app/diag.py` | HTTP 401/403/429 降级 warn | 9.22.0 | 其它网络错误仍 err |
| `scripts/bump_version.py` | verify 不再递归跑自身守卫测试 | 9.22.0 | 避免发版后版本树自证误报 |
| 计划文档 | `计划书/*.md` 归档到 `docs/archive/plans/20261124/` | 9.22.0 | manifest 记录 C5/硬件开放项去处 |

## B 批（2026-11-26，v9.24 候选；含 Rev21 P21-1..3）
| 文件/模块 | 变化 | 批次 | 连带影响 |
|---|---|---|---|
| `gcm/app/queue_runner.py` | tick 先 `window_slot`→`claim_slot` 再启动；失败保留槽位+`mark_run("error:…")` 不重试（防 tick 风暴）；成功 `set_slot_state(done)`；due 行带 `_due_path` | B1 | 改 tick 语义必跑 `test_b1_scheduler_ledger`+`test_s06`+`test_a14`+`test_g80_queue` |
| `gcm/app/queue_scheduler.py` | `already_ran` 边界改半开；`missed_run_allowed(end=, grace_hours=)` 6h 宽限；新增 `window_slot` | B1 | 纯函数；旧调用（不传 end）语义不变 |
| `gcm/db/queue_db.py` / `repo_db.py` | `scheduled_runs` 表 + `migrate_to_v9` + `claim_slot`/`set_slot_state`/`list_slots`；`_SCHEMA_VERSION=9`；FTS 降级后继续推进 v9 | B1 | docs/data-model.md 同步；`test_s03_migration_atomic` 覆盖降级推进 |
| `gcm/app/instance_bus.py`（新）/ `__main__.py` / `main_window.py` | 唤醒通道（127.0.0.1+token）+ `wake_requested` 信号 + 锁失败分支先唤醒后打印 | B2 | 纯 socket；`gcm/app` 不得引 Qt（边界守卫）；引用环敏感区已过 g69 |
| `gcm/util/path_guard.py`（新）/ `prune.py` / `cli.py` | `deletion_refusal` 第 4 道护栏；拒绝计 `skipped_dangerous` 且保留 DB 记录 | B3 | `test_r01_prune` 同步；拒绝原因走 tr（新键 zh/en） |
| `gcm/ui/startup_recovery.py`（新）/ `__main__.py` | 主窗构建 try/except→恢复对话框（打开目录必须走 util/openfolder）；重置设置改名备份 | B4 | 恢复路径禁读 settings/DB/主题；except 预算 +22 已登记 |
| `gcm/app/catalog.py`（新）/ `cli.py` / `mcp_server.py` | `build_catalog` + `--export-catalog` + `gcm://catalog` | B5 | 契约 docs/agent-contract §2.1f/§4.2；改资源必跑 `test_b5_catalog`+`test_g84_mcp_resources` |
| `scripts/dev_metrics.py` / `tests/test_g79_repo_hygiene.py` | 超限登记单一来源（tests 导入 scripts）；新增同步守卫 | Rev21 | 改登记集合只改 dev_metrics 一处 |
| 文档/台账 | README 功能表 4 处、data-model v9、test_ledger S69–S74、CLAUDE 规模数字、`docs/agent-quickstart.md`、`scripts/realcalls_quickstart.py` | Rev21/B | `doc_drift_check` DRIFT 0；`i18n_coverage` I18N OK |
| 测试 | 新增 `test_b1_scheduler_ledger` / `test_b2_instance_bus` / `test_b3_path_guard` / `test_b4_startup_recovery` / `test_b5_catalog`；测试文件 230→235 | B 批 | `_EXPECTED_TEST_FILES` 已同步 235 |
| `gcm/mcp_contract.py`（新）/ `mcp_server.py` | 协议常量/outputSchema/tool_result 拆出（800 行预算）；initialize 协商、content/structuredContent、-32601、坏帧守卫 | B5/Rev24 | 改工具形状必跑 test_g56_mcp* + export_contract --check |
| `gcm/app/exc_dump.py` / `__main__.py` | `install_faulthandler`→crash.log（不进诊断包）；GUI 入口与 error.log 并排 | B1 | test_exc_dump.TestFaulthandler（真实访问违例正/负例） |
| `gcm/git/service.py` | `_LONG_PATH_FLAG` 全链路、`_run_quiet`（CREATE_NO_WINDOW 全覆盖）、子模块块移到降级链后、空仓 fetch 复活、merge/rebase 补 env、取消→CANCELLED、分类链单源 | B3/Rev24 | 深路径 E2E + git 层回归 102 例；行数 2106（drift 守卫） |
| `gcm/app/applog.py` | 6 字段格式（版本/线程 Filter） | 7bo | test_applog 位置断言 |
| `gcm/app/engine.py` | 预检只认 success、退避接线分类化、去重 normcase | Rev24 | test_rev24_fixes.TestEngineAuditFixes/TestAdaptive 夹具同步 |
| `gcm/db/repo_db.py` | 导入 write_txn+剥凭据、upsert 刷 last_sync_at（bulk 不刷） | Rev24 | TestDbAuditFixes 3 例 |
| `gcm/http_api.py` / `cli.py` / `util/oplog.py` | CL 校验(isdigit)、--cli 任意位剥离、prune/oplog/CSV 出口打码 | Rev24 | 裸 socket E2E + cli 顺序用例 |
| `gcm/ui/theme.py` | `resolve_theme_name(contrast=)` 系统高对比→hc（仅 auto）+ `system_contrast_preference`（getattr 链，无 except） | Rev25 | 改解析规则必跑 test_rev25_theme_contrast + test_r15_auto_theme + test_g46_theme；除预算不可涨 |
| `gcm/ui/main_window.py` | `_wire_theme_watcher` 连对比度信号（有则连）、`changeEvent` 激活重查、auto 解析单源且同值跳过；`_on_diag_finished` 恢复诊断按钮；selftest git 探测 busy | Rev25 | 行数 3697（drift 守卫）；改主题重刷路径跑 test_rev25_theme_contrast |
| `gcm/ui/settings_panel.py` | 镜像测速/网络诊断触发禁用按钮（`_set_buttons_enabled`），完成槽恢复（含 GLOBAL_AUTH 早退） | Rev25 | test_rev25_busy_wiring + settings 171 例；行数 764 |
| `gcm/ui/diag_dialog.py` / `busy.py` | 导出诊断包 busy 包裹；busy 注释同步（镜像测速已改走按钮禁用） | Rev25 | test_rev25_busy_wiring + test_c2_ux |
| 测试/脚本 | 新增 `test_rev25_theme_contrast`(10) / `test_rev25_layout_matrix`(2) / `test_rev25_busy_wiring`(4) / `scripts/bench_result_flush.py`；测试文件 238→241 | Rev25 | `_EXPECTED_TEST_FILES` 241；README/CLAUDE 已同步 |
| `gcm/db/txn.py` / `repo_db.py` / `settings.py` | `write_txn` 记录 `started`（外层事务不代提交）；FTS 降级只看 `no such module/tokenizer`；keyring 旧单槽 proxy 迁回、token 置空 | Rev25.1 | test_rev25_db_hardening（10 例）；改事务/迁移/keyring 必跑该文件 + DB 回归 |
| `scripts/publish_release.py` | 直连兜底成功后不再查远端资产列表（改用公开下载 URL）；curl 补 `--post301/--post302` | Rev25.1 | test_rev25_publish_fallback（4 例） |
| `gcm/git/service.py` | Rev26：`_repository_state` 五态（worktree/bare/invalid/unknown/missing），`.git`+用户文件探测失败判 unknown 不清理；`_update` 按真实形态路由；bare 镜像/空仓恢复；`_resolve_remote_ref` 用 `%(upstream:short)`（本地 upstream 不再是 `./main`）；单调 clock budget 贯穿；`_head_sha/_remote_head` SHA 校验；`_git_out` 带 longpaths+CREATE_NO_WINDOW | v9.27.2 | 行数 2456（drift 守卫）；改状态判定/更新路由必跑 `tests.test_core.TestGitStateRecovery`(13) + `test_g58_mirror_failover`(58) + `test_g69_regressions.TestSyncDoesNotDeleteArbitraryDirs` |
| `gcm/app/errors.py` / `gcm/ui/failure_panel.py` | 新增 `CAT_BUDGET`（`time_budget`，不可重试，action_kind=open_settings，文案懒取 tr） | v9.27.2 | 新类别要同步 `test_c2_ux` 白名单闭包 + `docs/agent-contract.md` category 列表 |
| `gcm/ui/update_flow.py` / `gcm/ui/main_window.py` | 校验下载文件改后台线程（`gcm-verify-download` + `file_verify_checked` 信号）；`_can_show_modal` 叠加 `not _close_requested`；`_emit_log` 关窗后只写日志模型、不再武装渲染定时器 | v9.27.2 | `test_g80_verify_file`(17)；线程/关闭路径改动必跑；`_emit_log` 提前 return 依赖 `self.log.append` 在前 |
| `.github/workflows/ci.yml` / `scripts/gen_winget_manifest.py` / `docs/RELEASE_CHECKLIST.md` | tag push 只跑 packaging；winget 清单新增 `--check-version`（忽略非可复现的 InstallerSha256）；清单要求先推 main 再 `git tag && git push origin vX` | v9.27.2 | `test_publish.TestReleaseWorkflowTriggers`(3) + `test_g80_winget_manifest`(8)；改 job 集合/触发条件必跑 |
| `evidence/quality_baseline.json` / `tests/test_g84_quality_gates.py` | 发版重定棘轮基线（163 模块，超限 6）；超限集合断言改读 `dev_metrics.ACCEPTED_OVERSIZED` 单源 | v9.27.2 | 发版必 `quality_delta.py --update-baseline`，否则棘轮误报 |
| `scripts/ci_run_fast.py` / `scripts/gen_winget_manifest.py` / `tests/test_g69_regressions.py` | 发布后 CI 修复：`ci_run_fast` 装 Qt 槽异常打印钩子 + `QT_FORCE_STDERR_LOGGING=1`（PyQt6 槽异常静默终止进程 / Qt 无控制台 qFatal 无遗言）；winget 脚本 stdout/stderr 强制 UTF-8（cp1252 打印中文 `UnicodeEncodeError`）；`test_control_fixed_tmp_name_loses_updates` 半截 JSON 视为已观察到丢失 | 2d84c27/38e87ef/2fbabcf | 改 CI 运行器/清单脚本不再触发 `test_g80_winget_manifest`、`test_publish`、快集 |
| `gcm/http_api.py`（`GcmApiServer`） | `allow_reuse_address = sys.platform != "win32"`：Windows 的 SO_REUSEADDR 允许第二个 `--serve` 与第一个同时绑定同端口（违反「端口占用 → 退出码 2」） | 2026-12-17 | 改服务绑定/端口语义必跑 `tests.test_g66_patch.TestHttpApiBindHardening`（含 `test_second_server_same_port_rejected`）+ `test_g56_api_*`/`test_g69_security_fixes` |
| `scripts/select_tests.py` | 入口 stdout/stderr 强制 UTF-8（cp1252 控制台打中文 `UnicodeEncodeError` 丢 `run_unknown` 行） | 2026-12-17 | 改该脚本必跑 `tests.test_g84_quality_gates.TestSelectTests`（含 cp1252 子进程用例） |
| `.github/workflows/ci.yml` | 顶部 `permissions: contents: read`；6 处 checkout 加 `persist-credentials: false`；`test`/`e2e-smoke`/`fast-smoke`/`perf-baseline` 超时 30、`slow` 40 | 5f853c1 | 改 job 集合/权限/触发条件必跑 `test_publish.TestReleaseWorkflowTriggers` + `test_c1_wiring`；新增 job 需自设 `timeout-minutes` 与权限说明 |
| `scripts/ci_run_fast.py`（`_TracingResult`） | 每个用例开始前打印 `[ci_run_fast] test <id>`：`test_themes` 静默 exit 1 下次复发时从最后一行定位用例 | 3d817c8 | 改运行器输出格式需同步 `test_g66_patch` 中相关编码/子进程用例 |
| `gcm/app/release_fetch.py` | `ReleaseAsset.digest`（API `assets[].digest` 去 `sha256:` 前缀，小写 64 hex；null/缺失 → ""）；`_digest_hex` / `assets_from_release`（`latest_release_assets` 与 `pick_asset` 共用）；`to_dict` 增 digest | v9.27.3（C6） | 改 Release 解析必跑 `tests.test_rev17_release_fetch`（TestAssetDigest 3 例）+ `test_g44_url_updater`；`--fetch-release --json` 手写 dict 未加 digest（文档未列） |
| `gcm/app/updater.py` | `release_asset_digests(data)`（优先 digest，null 回退 body 同扩展名行）；`_body_sha_for`；`check_latest_with_sha(..., digests_out=None)` 仍是五元组，默认/注入 fetcher 两路都填 `{资产名: hex}` | v9.27.3（C6） | 改签名/返回形状必跑 `test_g44_url_updater` + `test_g66_patch` 线程守卫 + `test_g75_update_flow`/`test_g76_wiring`；除预算 826 已满，禁止新增 except |
| `gcm/ui/update_flow.py` | `expected_sha_for_file(path, digests, fallback)`（同名 → 同扩展名 → body 兜底）；`check_now` worker 传 `digests_out` 并写 `win._update_digests`；`on_checked` 一次性清空并把非空 dict 存 `win._last_release_digests`；`verify_downloaded_file` 基线 = `_last_release_sha` 或 `_last_release_digests` | v9.27.3（C6） | 行数 293（docs/architecture.md §4 已同步）；改校验流程必跑 `tests.test_g80_verify_file`（新增 zip digest 回归等 8 例：zip digest 2 + expected_sha_for_file 4 + digests 留存 1 + check_now 接线 1）+ `scripts/ui_click_acceptance.py` 相关断言 |
| `tests/test_themes.py` | 模块级 `QApplication` + `TestMainWindowTheme` 构造期短路 `QTimer.singleShot`（关窗后不再在后续用例触发 `_check_update_silent` 网络线程；3lm 卫生修复） | v9.27.3 | 不关闭 beads 3lm（根因未定位）；改 MainWindow 启动定时器需同步此隔离 |
| `tests/test_g44_url_updater.py` / `tests/test_g80_verify_file.py` / `tests/test_rev17_release_fetch.py` | 新增 17 例：`TestReleaseAssetDigests`(6，含 fetcher=None 生产路径 mock urlopen)、`TestVerifyFlowBehaviour` zip digest 回归 + digests 基线(2)、`TestExpectedShaForFile`(4)、`TestUpdateDigestsKept`(1)、`TestCheckNowDigestsWiring`(1)、`TestAssetDigest`(3) | v9.27.3 | 改 C6 行为必跑这三文件；负控：旧逻辑（只认 body 首个 sha）下 zip 判 mismatch；回退 worker 的 digests_out / 无 fetcher 分支的 update / 同名分支 / 大小写折叠 → 对应新用例各自红 |
