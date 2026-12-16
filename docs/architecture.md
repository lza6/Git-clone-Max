# Git-clone-Max 架构资产（2026-09-26 逆向生成；2026-10-19 校准）

> 依据真实代码（`gcm/` 下 101 个 `.py` 源文件（A-2-5 修正，2026-10-31 实测））整理，供交接/审计/后续迭代定位。
> **版本号不写死在本文件**：唯一事实源是 `gcm/__init__.py` 的 `__version__`（当前值见该文件）。

## 1. 分层架构

```
┌─────────────────────────────────────────────────────────┐
│ 入口层                                                     │
│  gcm/__main__.py（GUI/CLI 分发）│ cli.py（--cli/--json/--diag/--serve）│ mcp_server.py│ http_api.py  │
└──────────────┬──────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────┐
│ UI 层（PyQt6，全部离屏可测）                                  │
│  main_window.py（主窗/编排）→ settings_panel/manage_panel/    │
│  progress_table/statistics_dialog/failure_panel/help_dialog  │
│  onboarding/tray/theme(qss_validate)/download_tools          │
│  log_buffer/manage_model/repo_detail_dialog/local_repos_dialog│
│  scan_worker/retry_panel(重试队列)/engine_factory(引擎构造)/   │
│  diag_dialog(报告+诊断包导出)/event_panel(事件流查看器)         │
└──────────────┬──────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────┐
│ 应用层（无 UI 依赖，可独立测试）                                │
│  engine.py（统一调度）→ worker.py（并行克隆）                    │
│  event_bus.py（进程内事件流）· batch_state.py（批次状态机）      │
│  errors.py（三段式错误分类）· diag_bundle.py（诊断 zip）        │
│  retry_queue/watchdog/runtime_sessions/progress_gc           │
│  alerts/sched_reports/host_probe/diag/gh_api                 │
│  updater/notify/im_notify/clipboard_watcher/scanner/proxy/token│
│  single_instance/autostart/exc_dump/applog/system_theme      │
└──────────────┬──────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────┐
│ Git 服务层                                                    │
│  gcm/git/service.py（clone/fetch/merge/mirror/LFS/SSH/弱网降级）│
│  gcm/git/archive.py（git archive 快照）                        │
└──────────────┬──────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────┐
│ 数据层（SQLite + JSON 文件）                                   │
│  repo_db.py（WAL/BEGIN IMMEDIATE/迁移链）→ settings.py（加密     │
│  落盘）/history.py/lists.py/runtime_sessions/progress_gc        │
│  gcm/util/filelock.py（跨进程写锁）                             │
└─────────────────────────────────────────────────────────┘
```

## 2. 核心数据流（下载链路）

```
用户输入 URL → url_lib.parse_urls → RepoSpec[] → engine.launch
  → 去重(folder_name) + 批次流控(≤64 惰性补投) + 断点预检
  → worker(CloneWorker) 调 GitService.sync
      ├─ 弱网降级 treeless → depth1
      ├─ 按 host 注入凭据/镜像/LFS/代理
      └─ 结果 SyncResult 回传
  → engine._on_result：DB 落库 + progress 内存态 + 重试/会话更新
      + EventBus 发布 task_result/task_error（SSE/诊断包消费）
  → engine._on_worker_done：GC + 并发记忆持久化 + batch_finished 事件 + finished 信号
  → UI 进度表/日志/统计更新
```

## 3. 关键设计决策（各 1 行，详见 docs/adr/）

| ADR | 决策 |
|-----|------|
| ADR-001 | 引擎统一调度：worker 不写 DB/不做状态，全部收敛到 engine 单线程（避免 SQLite 并发写死锁） |
| ADR-002 | 断点续传用 progress.json 原子写 + 进程级锁；批次 ≥64 惰性补投防 OOM |
| ADR-003 | 凭据加密落盘（DPAPI/Keyring/XOR 降级）+ redact 全出口打码 |
| ADR-004 | 生态 agent 化：CLI --json 契约 + MCP 只读 + HTTP API 默认只读（显式 enable 才可写） |

## 4. 模块规模基线（2026-12-17 v9.27.3 实测，`python scripts/dev_metrics.py` 可一键复测）

| 模块 | 行数 | 职责 |
|------|------|------|
| `gcm/ui/main_window.py` | 3734 | 主窗编排（已登记技术债；引擎构造在 `engine_factory.py`、顶栏齿条在 `status_strip.py`、批次结论条在 `batch_conclusion.py`） |
| `gcm/git/service.py` | 2456 | Git 操作全链路（`_update` 已拆为 `_update_bare_mirror`/`_fetch_remote`/`_merge_remote`） |
| `gcm/app/engine.py` | 1865 | 调度/并发/进度/重试/会话/事件发布 |
| `gcm/ui/progress_table.py` | 808 | 进度表（delegate→`progress_delegate.py`、批次总览→`batch_overview.py`、结果文案→`result_labels.py`、行动效→`row_anim.py`、左缘刻度→`edge_ruler.py`） |
| `gcm/db/repo_db.py` | 791 | SQLite 数据层 |
| `gcm/ui/settings_panel.py` | 789 | 设置 UI（分组构建器在 `settings_groups.py`） |
| `gcm/ui/settings_groups.py` | 800 | 设置分组构建器（7 个组） |
| `gcm/ui/theme.py` | 381 | 主题状态（当前主题/强调色）+ 日志模型 + 兼容再导出 |
| `gcm/ui/typography.py` | 113 | 三字族 + 七级字号阶梯（QSS 字符串 + QFont 两条路径） |
| `gcm/ui/palettes.py` | 274 | 四套色板 + 设计 token + 对比度工具（Rev11：panel_primary/signal_dim、6 档 accent 预设） |
| `gcm/ui/qss_build.py` | 386 | QSS 拼装（由色板/token/排版角色生成，含 reduced-motion 分支；Rev11：三档卡面权重） |
| `gcm/ui/status_strip.py` | 249 | 仪表齿条（进程运行态读数） |
| `gcm/ui/status_pill.py` | 165 | 状态形状编码 + 表格 pill delegate |
| `gcm/ui/batch_overview.py` | 74 | 批次完成度条（与齿条职责分离） |
| `gcm/ui/result_labels.py` | 82 | 状态/动作/耗时用户可见文案（唯一来源，走 tr） |
| `gcm/ui/settings_actions.py` | 347 | 设置页动作型回调（字段写入 wiring / 钩子确认 / 数据目录迁移） |
| `gcm/ui/update_flow.py` | 293 | 更新检查三段（手动/结果槽/启动静默）+ 离线文件校验（C6：按资产 digest 取基准）+ 唯一 patch 点约定 |
| `gcm/ui/settings_workspace.py` | 237 | 设置页 72/28 分割 + 窄窗分组下拉（Rev15 R15-03/04） |
| `gcm/ui/log_panel.py` | 62 | 黑匣子日志组构建（Rev15 R15-00 从 settings_panel 迁出） |
| `gcm/ui/manage_table.py` | 152 | 管理页列宽策略/持久化 mixin（Rev15 R15-00 从 manage_panel 迁出） |

> 当前 **5 个**文件超项目硬上限 800 行（`main_window` / `service` / `engine`，
> 以及生成式字典 `gcm/i18n/zh.py` / `gcm/i18n/en.py`；后两者一行一条文案，
> 拆分无意义），已登记为显式接受的技术债（见 `CLAUDE.md` §6）。行数会随迭代漂移，故本表的数字由
> `scripts/doc_drift_check.py` 守卫（容差 ±5 行）：改代码不更新本表 → `DRIFT n` 非 0 退出。
>
> G75 的边界补充：视觉层不再"什么都塞 `theme.py`"。**新增颜色/字号/文案/自绘控件必须先想清楚
> 归哪个模块** —— 色值→`palettes`、字号字族→`typography`、QSS→`qss_build`、状态形状→`status_pill`、
> 用户可见结果文案→`result_labels`。`theme.py` 只保留主题状态与兼容再导出。
> 数据模型与迁移链的权威文档是 `docs/data-model.md`。

## 5. 可观测性现状

- 日志：app.log（RotatingFileHandler 5MB×3，**Formatter 层落盘即 redact**）+ error.log（excepthook 兜底）
- 诊断：CLI --diag --json（网络+环境体检）/ help 排错地图 / G53 存储看板
- **事件流**：`app/event_bus.py`（非进度 500 条 + 进度 200 条双缓冲、回放、类型过滤、出站打码）
  → 本地 HTTP `GET /api/events`（SSE：Last-Event-ID 续传 / 并发上限 / 30s 写超时）+ `GET /api/events/snapshot`。
  设置页「本地 API / 事件流」可在 **GUI 进程内**托管该服务（默认关、仅回环）；
  独立 `--serve` 进程与 GUI 的事件总线不互通。
- **诊断包**：`app/diag_bundle.py` 把报告 + 最近事件 + app.log/notify.log 尾部
  打成已打码 zip（主窗口「诊断包」按钮 / 诊断对话框导出）
- 自检：启动耗时记录 + health_check.py 产物健康
- 局限：无远程 Metrics/Tracing（桌面单机工具，无服务端）；如需 SaaS 化需引入结构化遥测
