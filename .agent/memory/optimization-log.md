---
topic: optimization-log
updated: 2026-12-16
owner: Builder
---
# 优化记录与基线（optimization-log）

## 测试耗时基线

| 项 | 耗时 | 备注 |
|----|------|------|
| 快集全量（2458 用例，2026-11-30 实测） | ~10 min | Windows 本机含 coverage；CI 同 job 9m43s |
| 慢集（全量 discover，2026-11-30 实测） | ~15 min | 本机；CI 独立 `slow` job 更快 |
| 质量闸（ruff+mypy） | ~30 s | 每次改 gcm/ 必跑 |
| PyInstaller 构建（增量缓存） | ~1 min（57 s 实测） | 首次全量仍有 ~10 min |
| 截图审计（40 张） | ~1.5 min | 离屏 |
| health_check（含 exe 启动冒烟） | ~6 s（smoke 2305ms） | 发布前必跑 |

## 性能相关（历史）

- 本地扫描提速 ~95x（150s → 1.6s，v8.0.2）：纯文件读 + 线程池 + junction 跳过 + 批量事务写库。
- 日志渲染：`LogBuffer` 由「常驻 120ms 循环定时器」改为「有积压才武装的单次定时器」——
  空转不再唤醒事件循环（v9.4.0）。
- 引擎：并发 32 + 流控 64 惰性补投 + 250ms 行合并 + 100ms 进度心跳。

## 本轮（v9.4.5/v9.4.6）

- 移除测试运行器的 `gc.disable()`：不再整轮囤积循环垃圾（内存回落），
  且 CI 在正常 GC 下三平台全绿。
- 审计写盘加锁：并发 40 线程从「丢行/空行」变为 30/30 稳定。

## G71（2026-10-19）
- `service._update` 337→105 行；`MainWindow._launch` 153→124；`_build_download_tab` 191→35。
- EventBus 将进度事件分离缓冲，避免 32 并发 × 10Hz 在 1.5s 内冲掉错误历史。
- 原子写唯一 tmp + fsync；并发 4×30 次写无异常、无 tmp 残留。
- 快集耗时约 8–10 分钟（Windows 本机），覆盖率 81%（门禁 81）。
- 打包：exe 41,173,858 B；portable zip 79,482,799 B（314 条目）；健康检查 28.999s（首次解包）。
- G72：app.log 落盘打码按需触发（仅含凭据特征时跑正则）；诊断包 zip 并发导出无撞名；
  SSE 并发上限 16/写超时 30s；重试 jitter 打散尖峰、单 tick ≤50。

## Rev14（2026-11-06）
- 启动分段（离屏）：qt_import 21.3 / ui_import 94.5 / ctor 144.9 / first_frame 15.7 = **282.1ms**；
  打包 exe 历史 3815ms（不同口径，禁止混算）。ctor 仅占 exe 3.8% → 「启动优化」判定 CUT。
- 重排（resize→processEvents）：**4.1–10.3ms**，8 尺寸 × 3 字号全部 ≤16.7ms 帧预算。
- `_apply_layout_for_width` **0.01ms/次**、`_apply_layout_mode` **0.03ms/次** →
  「列遍历优化」归因错误，CUT（重排成本在 Qt 布局内部）。
- 整窗 `setStyleSheet` **42.6–49.7ms**（已低于 80ms 目标）→ 「主题切换优化」CUT。
- 首帧后位移 `first_frame_moves=31`（CLS 等价，目标 0）—— **未达成**，来源 show 后 150ms 去抖重算。
- 500 行 `add` 32.22ms / `update` 2.02ms / `progress_widgets=0`。

## Rev23（2026-11-30）基准

| 基准 | 结果 | 备注 |
|---|---|---|
| `bench_resize`（8 尺寸 × 3 字号） | over_budget 0 · first_frame_moves 0 · late_moves 0 · reflow 7–11ms | B4 布局改动后无回归；`evidence/v9250-bench-resize.json` |
| `bench_scale`（500/1000/3000 仓） | 3000 仓 list_repos 14.88ms · page50 0.69ms · LIKE 5.08ms · set_rows 6.57ms；prune@100k 238.4ms | 一次性灌库 6.6s 属建库成本；`evidence/rev23-b4b5.json` |

## Rev26（2026-12-16）基准

| 基准 | 结果 | 备注 |
|---|---|---|
| 结果行回灌 `bench_result_flush.py --rows 500` | p50 6.526ms · p95 8.975ms · max 10.934ms · over_100ms 0 · progress_widgets 0 | 无回归，不优化；`evidence/rev26-bench-result-flush.json` |
| 64MB 下载文件校验（后台线程） | 直接哈希 53.9ms · 点击到弹窗 77.7ms · GUI 最大停顿 14.3ms（p95 11.1ms）· 按钮禁用/恢复、成功弹窗 | 同步哈希 64MB 曾冻结 GUI 约 50ms+；异步后最大停顿进 16.7ms 帧预算；`evidence/rev26-bench-verify-async.json` |
| 快集规模 | 本机 2536 例 · 0F · 0E · skip6 · 81%（含 coverage，~9 min）；CI windows 2536 例 · 0F · 0E · skip12 | `evidence/rev26-fast-r2.log`；CI run 49802847958 |
| 产物 | exe 43,993,253B（较 v9.27.1 +35,502B）· portable.zip 84,303,856B（+57,779B，488 条目） | 终版（复审修复后）重建；`evidence/v9272-health-local.json` |
| 启动冒烟 | 本机 health smoke 1803ms；Release 独立下载产物 smoke 2305ms | `evidence/v9272-health-local.json`、`evidence/v9272-health-release.json` |
