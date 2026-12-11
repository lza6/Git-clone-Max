## Summary

只读复审，未改动任何文件。范围：`9.27.1`（工作区未提交）相对 `45c6b7f`，外加 `45c6b7f` 落地但本次验收依赖的四处接线。

实测结论（`.venv` + `QT_QPA_PLATFORM=offscreen`，24 条已完成结果 + 快捷填充行常驻）：

| 窗口 | 档位 | 折叠 | 可见结果行 |
|---|---|---|---|
| 1024×768 | S | 是 | 9 |
| 1100×819 | S | 是 | 11 |
| 1200×840 | M | 否 | 3 |
| **1240×840（默认窗口）** | M | 否 | **3** |
| 1280×800 | S | 是 | 10 |
| 1366×768 | S | 是 | 9 |
| 1440×900 | M | 否 | 5 |
| 1440×950 | M | 否 | 7 |
| 1440×1000 | L | 否 | 9 |

`1240` 宽、高度 810→1000 的逐档扫描：h=830 折叠 11 行，h=835 展开 3 行。

即：Rev25 声称修掉的「窗口越高结果越少」，只在 S 档修掉了；M/L 档原样保留，并且**默认窗口正好落在最差那一格**。

其余重点项（`_run_selftest` busy、诊断恢复、`changeEvent` 对比度、`settings_panel` 按钮恢复、四个新脚本/夹具）逐条查过，问题集中在下面四条，没有引用环、lambda 捕获 self、跨线程写控件这类硬伤。

## Critical Issues

**1. `gcm/ui/main_window.py:832-833` — 折叠阈值把 120px 余量做成 compact 专属，M/L 档的倒挂没修**

```python
_fold = int(self.height()) < (
    tools_fold_height(_scale) + _qh + (120 if compact else 0))
```

`_qh`（快捷填充行，实测 44px）无条件计入，但 120px 只在 `compact` 时计入。结果是两个阈值：S 档 954、M/L 档 834。M 档 835~953 这一整段仍然展开，而展开态下顶部常驻区吃掉的空间恰好就是那 120px，所以：

- 默认窗口 1240×840 → 3 行（`_pp_rows_floor=128` 的设计下限，全库最差）；
- 往上拖到 954 之前一直是 3~7 行；跨进 S 档（比如缩到 1280×800）反而变成 10 行。

这不是"设计取舍"，因为同一条注释（`main_window.py:823-827`）自己写着"实测 1440 宽下 950 高展开才有 7 行结果（900 高只有 5 行），故额外留 120px 余量"——按这个理由，900 高就不该展开，而实测它展开了。

**2. `tests/test_rev13_adapt.py:139` — 注释描述的折叠行为在代码里不存在**

> `# 1440×900 现在属于"应折叠"区间；用 1000 高验证展开态。`

实测 1440×900：`breakpoint_name` 返回 `M` → `is_compact_bp("M")` 为假 → 阈值 834 → `folded=False`，`rows=5`。测试改成 1000 只是碰巧仍然通过，注释把"没实现"写成了"已实现"。这是 issue 1 的症状，不是独立 bug，但它让后来人以为 M 档已经覆盖。

**3. `scripts/ui_screenshot_audit.py:176-179` — 夹具仍然是自相矛盾的：24/24 终态行都画着进度条**

```python
win.progress_panel._on_worker_result(i, res)      # 内部把 _progress_values[i] = -1（终态清进度）
win.progress_panel._progress_values[i] = (i * 13) % 100   # 紧接着覆盖回 0/13/26/…
```

`progress_delegate.py:58,68` 只要 `pct >= 0` 就画进度条并显示 `"{pct}%"`。实测复现：

```
row 0 success 0     row 1 success 13    row 2 failed 26
row 3 skipped 39    row 4 conflict 52   row 5 skipped 65
terminal rows still showing a progress bar: 24 /24
```

所以 `docs/screenshots/download_*.png` 里"成功 / 克隆完成"的行走着 13%/26% 的进度条。Rev25 只把 `RUNNING` 换掉了，同一类自相矛盾（终态 + 运行态视觉）还在，而这次这些 PNG 全都重新提交了。

**4. `tests/test_rev25_layout_matrix.py:168` — 保底行数守卫挑的三个尺寸刚好绕开默认窗口和整个 M 档**

```python
for size, floor in (((1024, 768), 7), ((1280, 800), 7), ((1440, 1000), 7)):
```

1024×768 在改动前（阈值 790）就已经是 768<790 → 折叠 9 行，改前改后都绿；真正被这个 guard 抓住的只有 1280×800。而问题最严重的 1240×840 和 1440×900 一个都没进表，所以 issue 1 能全绿通过。守卫本身可信（用 `rowViewportPosition + rowHeight` 判真实裁剪，不是 `isVisible()`），选的样本不可信。

## Required Changes

1. **把 120px 余量改成无条件**：`tools_fold_height(_scale) + _qh + 120`，删掉 `compact` 分支。
   取舍：832~954 之间的 M/L 窗口会转折叠态，工具行（打开目录/失败汇总/重试队列/诊断包）进「更多 ▸」——入口不丢，这是 Rev13 已建立的既有契约；换来的是该区间结果行数从 3~7 涨到 9~11，并且随窗口高度单调。已核对：这样改不会破坏 `test_tall_window_unfolds_everything`（1440×1000 > 954 仍展开）、`test_matrix_all_tiers_and_tabs`（900×480 / 1024×600 / 1100×820 折叠态下 `_DOWNLOAD_ALWAYS` 都在常驻行）。
2. **`tests/test_rev25_layout_matrix.py:168` 补 `(1240, 840)` 与 `(1440, 900)`**，floor 仍取 7。这两条是 issue 1 的守门断言，缺了它们下次还会漂回去。
3. **`scripts/ui_screenshot_audit.py:179` 删掉 `_progress_values` 那行**（或移到 `_on_worker_result` 之前）。终态行不该有进度值；运行中态的进度渲染已由 `test_progress_ui` 覆盖，截图不需要伪造。
4. **`tests/test_rev13_adapt.py:139` 注释改成实况**：1440×900 目前展开 5 行；若按第 1 条修完应变为折叠，届时再把这句写成"→ 折叠区间"，并顺手把 `resize(1440, 1000)` 改成真正跨越新阈值的高度。

## Suggestions

- `scripts/ui_click_acceptance.py:82` 的 `win.btn_selftest.isEnabled()` 不可证伪：`_run_selftest` 是同步调用，`busy()` 的 `with` 进出在同一个栈帧里，断言执行时按钮必然已恢复（证据里 `enabled=True` 就是这么来的）。想测忙态，只能在 `busy` 内注入回调断言，或者把 `git --version` 挪到 worker。
- 同一类问题的更大面：`busy()` 现在包的是**阻塞 GUI 线程**的同步操作（自检 `subprocess.run` 最长 10s、`export_report`、`build_diag_bundle`、`db.backup_to`）。禁用按钮在阻塞期间不会重绘，用户看不到"忙"，只看得到卡住。要么这些入口下沉到线程，要么承认 busy 在这些点位只提供事件流观测、不提供视觉反馈。
- `settings_panel.py:717` / `main_window.py:1334` 用裸 `_set_buttons_enabled` 而不是 `busy()`，因此没有 `finally` 保证。线程创建失败（`Thread.start()` 抛 RuntimeError）会让 `btn_diag`/`btn_selftest` 永久灰掉，与 `busy.py` 头部写的"退出**必恢复**"不符。加一层 `try/finally` 或统一走 `busy()`。
- `settings_panel.py:384` 有 `_mirror_probe_busy` 防重入，`_run_diag` 没有；`_diag_saved` 会被第二次调用覆盖。当前靠按钮禁用挡住，但按钮不在唯一入口上（菜单/快捷键）时会退化成"两次诊断、两个对话框、按钮回不来"。
- `scripts/ui_screenshot_audit.py:281` 的 `mock.patch("gcm.app.event_bus.time.time", ...)` 实际 patch 的是 stdlib `time` 模块本身（`gcm.app.event_bus.time` 就是那个模块对象），整个进程的 `time.time()` 都被冻结。目标达成了，但副作用范围比看起来大；改成 `mock.patch.object(event_bus_module, "time", FrozenTime)` 之类更窄的替换更安全。
- `scripts/ui_click_acceptance.py:116` 用固定 `QTest.qWait(300)` 等备份落盘。当前 `backup_to` 是同步的所以不炸，但同文件别处已有 `wait_until`，统一用它更抗机器抖动。`scripts/ui_click_acceptance.py:101` 注释说"按钮保持可用"，实际只断言了日志。
- `scripts/ui_click_acceptance.py:159` 的 `diag_bundle_no_plaintext_tokens` 只扫 `ghp_` / `glpat-`。诊断包是"可外发"物，补 `github_pat_`、`gho_`、`ghu_`、`xoxb-` 四个前缀只是加长一个元组，成本可以忽略。
- `gcm/ui/main_window.py:767` 每次 `ActivationChange` 都跑一次 `resolve_theme_name("auto")`（Windows 下读注册表）。alt-tab 频繁时是每秒数次注册表读。加个"距上次检查 <1s 就跳过"的时间闸即可，不需要轮询。
- `scripts/ui_click_acceptance.py:82` 附近的 busy 分支里，`gcm/ui/download_layout.py` 的 `act.triggered.connect(btn.click)`（菜单项复用按钮槽）不会同步按钮的 `isEnabled` 状态——折叠态下菜单项显示为可用，只是 `QAbstractButton.click()` 自己会因禁用提前返回。`folded_more_menu_available` 里 `all(a.isEnabled())` 断言因此测不到任何东西。这不属于本次 diff，记一笔。

## Verdict

**有真缺陷，不通过。** 一条必修（`main_window.py:832-833` 的 compact 条件把修复范围砍掉了 2/3，默认窗口 1240×840 仍是最差状态 3 行），一条必修（`ui_screenshot_audit.py:179` 让验收截图继续自相矛盾），一条守卫补样（`test_rev25_layout_matrix.py:168`），一条注释纠偏。

已验证跑过的：`tests.test_rev25_layout_matrix`（3 tests OK）、`tests.test_rev13_adapt.TestToolsFold`（5 tests OK）、两份 evidence JSON 全 pass、两组自建探针（折叠/行数扫描、夹具进度值复现）。未跑：快集全量、`ruff`、`mypy`、真实 exe E2E（本次判断不依赖它们）。

**风险提示**：`_run_selftest` 的 `subprocess.run(timeout=10)` 在 GUI 线程上，git 卡住时窗口会无响应最长 10 秒——这是既有行为，不是本次引入，但 `busy()` 的接线让它看起来像"有反馈"，实际没有。

---

**一句话**：本次改的是"哪一档折叠"，而问题在"除 S 档以外的每一档都还倒挂着"，默认窗口就是受害现场。
