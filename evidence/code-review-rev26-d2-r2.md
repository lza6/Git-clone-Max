# 复审结论（第 2 轮）

## 发现

无。在给出的 diff 内，我没有发现由本轮修复新引入的缺陷：`CAT_BUDGET` 从分类、文案、动作类型到建议文案已经全链路一致；`verify_downloaded_file` 的线程化改动与 `_close_requested`、`_can_show_modal` 两个守卫也彼此吻合，并且异常路径不会让 UI 卡死。

逐点核查如下（以下均为静态核对，依据是 diff 和项目方引用的行）：

- `errors.py` 新增 `CAT_BUDGET`：`_make` 特判、`category_label` 特判、`_CATEGORY_ACTION_KIND` 映射 `"open_settings"`、`classify_error` 在取消判断之后插入 `elif _is_budget_text(text)`。这是正确的插入位置：预算耗尽文案不含取消关键词，且先于磁盘和网络分支。`from ..i18n import tr` 与原有 `from ..git.service import _is_networkish_error` 属于同一类跨模块引用，没有新增循环依赖方向。
- 新增 13 + 16 个 i18n key 在 `zh.py` 与 `en.py` 中成对存在；`{e}`、`{v}`、`{exp}`、`{act}`、`{label}` 占位符与调用处一致；这些 key 覆盖了本段代码的全部 `tr()` 字面量（我逐一对照过 `_make`、`category_label`、`_CATEGORY_SUGGESTIONS`、`verify_downloaded_file`、`on_file_verified` 中的新 key）。
- `update_flow.py`：`_verify_file_running` 的置位和复位闭环成立；线程启动失败分支恢复按钮与状态栏；`on_file_verified` 先用 `suppress(Exception)` 恢复 UI，再判断 `_can_show_modal()`，当窗口已销毁时 `isVisible()` 抛出 `RuntimeError`，该调用被 `except` 处理为 `False`，随后走日志分支并被 `suppress` 捕获，因此不会崩溃；`_worker` 的默认值 `(actual, outcome)` 和 `verify_by_sha256` 解包顺序与基线一致；`contextlib.suppress(RuntimeError)` 只兜住对象删除场景。
- `main_window.py`：`_emit_log` 的提前返回放在 `self.log.append` 之后、`self._log_buffer.append` 之前，正好把“写入日志模型”和“添加渲染缓冲并重新启动定时器”分开，注释与位置相符；`_can_show_modal` 增加 `_close_requested` 判定，并在 `try` 内，不会引入异常路径；新增的信号连接与槽的签名 `(str, str, str)` 一致。
- `worker.py`：`time_budget=getattr(svc, "time_budget", 0.0) or 0.0` 把 `None` 和缺失值归并为 `0.0`（无预算语义），与 `_is_budget_text` 只在有预算文案时才触发的设计一致。

## 上轮发现核对

1. [P2] `open_settings` 动作消费方缺失 → **不成立**。`errors.py` 的 `ACTION_KINDS` 已含 `"open_settings"`（约 L103，与 diff 中 `_CATEGORY_ACTION_KIND` 原行号 107 的水平一致），`failure_panel.py:256` 与 `error_dialog.py:57` 按 `kind in ("open_settings", "switch_mirror")` 统一处理；diff 只新增 `CAT_BUDGET: "open_settings"` 映射，没有新增未消费的 kind。
2. [P2] `categorize_failure` / `failure_category_label` 未处理 `CAT_BUDGET` → **不成立**。`failure_panel.categorize_failure` 直接返回 `classify_error(message, detail).category`，`failure_category_label` 直接返回 `category_label(category)`，而本轮 `category_label` 已对 `CAT_BUDGET` 返回 `tr("时间预算用尽")`；`_CATEGORY_SUGGESTIONS[CAT_BUDGET]` 也在本 diff 中补齐。
3. [P2] `_is_budget_text` 可能大小写敏感或不存在 → **不成立**。`service.py:142-144` 对英文做 `.lower()` 再匹配 `"time budget"`；中文 `"时间预算"` 不需要大小写处理。归类侧传入的是未转小写的 `text`，但函数内部自行处理了这一点，因此中英文 `tr()` 输出（`已用尽时间预算…` / `Time budget exhausted…`）都能命中；该判断先于磁盘、网络分支，且预算文案不含取消关键词。
4. [P3] `btn_verify_file` 属性名可能不存在 → **不成立**。`settings_groups.py:495` 定义 `owner.btn_verify_file`，`497` 连接 `owner.verify_downloaded_file`；即便个别测试替身缺该属性，两处 `getattr(..., None)` 和 `suppress(Exception)` 也已兜住。
5. [P3] 线程启动失败分支绕过 `_can_show_modal` → **接受不修**。`Thread.start()` 抛错发生在按钮点击的同步栈内，期间没有事件循环让出，`_close_requested` 不可能在函数内翻转；这与项目“不为不可达场景加防御”的范围约束一致。
6. [P3] `on_file_verified` 的 suppress 包住导入/写日志 → **接受不修**。该分支只在窗口不可见或关闭中时进入；`_fmt_dt` 为 `main_window` 模块级函数（基线既有），`_emit_log` 在关闭状态下仍先写日志模型再返回；此处异常被吞掉只影响关窗瞬间的一条日志，不构成状态卡死（按钮与状态栏的恢复在 suppress 之外、先执行）。

## Verdict: PASS

审查范围仅限给出的 D2 diff 及项目方引用的代码片段（无工具环境），未看到完整文件；项目方引用的 diff 外行号（`errors.py:103`、`failure_panel.py:256`、`error_dialog.py:57`、`service.py:142-144`、`settings_groups.py:495/497`）与 diff 的偏移量、语义自洽，均予采信。唯一不在 diff 内的前提：`closeEvent` 若 `ignore()` 关闭请求，需要把 `_close_requested` 复位；否则 `_can_show_modal` 与 `_emit_log` 的守卫会一直为真。该处属于既有代码，本轮未改动，不作为本轮发现。
