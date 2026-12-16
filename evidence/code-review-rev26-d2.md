# 复审结论

仅基于所给 diff（HEAD=20dff8b，覆盖 update_flow / main_window / worker / errors / failure_panel / i18n）静态核对，未运行测试。

## 发现

- [P2] `gcm/app/errors.py:115`（`CAT_BUDGET: "open_settings"`）新增的动作枚举值在 diff 内看不到消费方 — `_CATEGORY_ACTION_KIND` 的值被错误面板用来生成操作按钮；本次只新增了 `"open_settings"`，而 `failure_panel.py` 的 diff 只改了 `__all__` 与 `_CATEGORY_SUGGESTIONS`，未见把 `"open_settings"` 映射到按钮动作的代码。若 UI 侧没有 `open_settings` 分支，时间预算错误会落回默认分支（`copy_diag`），用户点不到“去设置页提高预算”。证据：diff 内唯一修改 failure_panel 的行为是建议文案。最小修法：确认 `failure_panel` / 错误面板渲染处识别 `open_settings` 并绑定打开设置页动作；若已有，补上对应测试断言。
- [P2] `gcm/ui/failure_panel.py:54` 分类集合不完整 — 仅把 `CAT_BUDGET` 加进 `__all__` 和 `_CATEGORY_SUGGESTIONS`，未见 `categorize_failure` / `failure_category_label` 对 `CAT_BUDGET` 的处理。若这两个函数维护独立标签表或白名单（而非直接委托 `errors.category_label`），预算错误会被归成“其它”。证据：diff 未触及这两个符号。最小修法：核对并补齐映射；确保 `categorize_failure(info)` 对 `CAT_BUDGET` 返回 `CAT_BUDGET`。
- [P2] `gcm/app/errors.py:292`（`elif _is_budget_text(text)`）传原始大小写 `text`，前置代码已有 `low = text.lower()` — 若 `_is_budget_text` 内部未自行 `.lower()` 而只做 `"time budget" in s` 判定，英文界面 `"Time budget exhausted…"` 首字母大写会漏判，budget 错误会掉进后面 `_is_networkish_error` 或 `retryable=True` 分支，违背“预算耗尽不可自动重试”的目标。同时 diff 未包含 `gcm/git/service.py` 的 `_is_budget_text` 定义，需确认该符号已随本轮提交存在，否则 `from ..git.service import _is_budget_text` 直接 ImportError 让整个 `errors` 模块不可用。最小修法：确认实现存在且大小写无关匹配；或改为传入 `low`。
- [P3] `gcm/ui/update_flow.py:143`（`getattr(win, "btn_verify_file", None)`）按钮属性名硬编码且被 `suppress(Exception)` 吞掉 — 若 `MainWindow` 实际属性名不是 `btn_verify_file`，禁用/恢复静默失效：用户看不到“校验中”按钮禁用反馈，statusBar 提示仍在，防重入靠 `_verify_file_running` 标志仍成立。证据：diff 未展示按钮创建处。最小修法：核对属性名，或改为直接引用已验证存在的控件。
- [P3] `gcm/ui/update_flow.py:150` 线程启动失败分支弹 `_msgbox().warning(...)` 未过 `_can_show_modal()` — 与 `on_file_verified` 守卫不一致。该路径同步执行，窗口通常可见，风险低；若与关窗流程并发则可能在关闭中弹模态。最小修法：同 `on_file_verified` 走 `_can_show_modal()` 判断，否则写日志。
- [P3] `gcm/ui/update_flow.py:190`（`on_file_verified` 非模态分支）整个 `with contextlib.suppress(Exception)` 包住 `from .main_window import _fmt_dt` 与 `_emit_log` — 若 `_fmt_dt` 导入失败或 `_emit_log` 抛异常，校验结论既不弹窗也不落日志（静默丢失）。证据：`_fmt_dt` 在 `main_window` 中的定义未出现在 diff。最小修法：确认 `_fmt_dt` 符号存在；至少把导入放在 `suppress` 外或失败时用 `statusBar` 兜底。

（以上 1–3 为需确认的接线缺口：若完整代码中相应消费方/函数已存在，则本轮改动无其它实质缺陷。）

## 验证过的点

- 信号参数顺序闭合：`file_verify_checked = pyqtSignal(str, str, str)`，`emit(str(actual), str(outcome), expected)`，槽 `_on_file_verify_checked(self, actual, outcome, expected)` 与 `on_file_verified(win, actual, outcome, expected)` 一致，连接在 `__init__` 已建立。
- 按钮恢复路径覆盖：成功/失败/异常（`_worker` 内 `suppress(Exception)` 保底 `OUTCOME_UNREADABLE`）、线程启动失败（`except` 分支恢复 `_verify_file_running=False` 与 `setEnabled(True)`+`clearMessage`）、`_can_show_modal()` 为 False（仍恢复按钮后写日志）。重复点击由 `_verify_file_running` 在入口拦截；`QFileDialog` 期间为模态不会重入。
- `_can_show_modal()` 叠加 `not _close_requested`，关闭过程中抑制模态，符合目标；`_emit_log` 在 `self.log.append` 之后才检查 `_close_requested` 并 return，日志模型仍保存条目，仅跳过 `_log_buffer` 渲染（避免关闭后重新武装定时器），逻辑自洽。
- i18n 占位符核对：`{e}`、`{v}`、`{exp}`/`{act}`、`{label}`、`{rc}`、`{path}` 在新增的 zh/en 键中均一一对应；errors.py 用到的四个预算键（`单仓时间预算已用尽`、`本次仓库操作已达到设置中的单仓时间预算。`、`可在网络稳定后重试…`、`时间预算用尽`）在两份字典中均存在；`failure_panel` 的 `_CATEGORY_SUGGESTIONS[CAT_BUDGET]` 文本键也存在。
- 循环 import：`errors.py` 新增 `..i18n.tr` 与 `..git.service._is_budget_text`；i18n 为纯字典层、`errors` 已依赖 `git.service`（`_is_networkish_error`），未引入新的回边。`update_flow` 对 `main_window` 是函数内延迟导入，无循环。
- `worker.py` 透传 `time_budget=getattr(svc, "time_budget", 0.0) or 0.0`，对缺省 service 容错，不会因 `None` 或缺失字段崩溃。

## Verdict: CHANGES_REQUIRED

需确认/补齐：`open_settings` 动作消费方、`failure_panel` 的 `categorize_failure`/`failure_category_label` 对 `CAT_BUDGET` 的处理、`service._is_budget_text` 的存在性和大小写匹配。其余路径核对通过。未提供测试 diff，无法评测试是否假绿。
