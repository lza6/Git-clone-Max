"""更新检查流程（G77）：手动检查 / 结果槽 / 启动静默检查。

## 为什么从 `main_window.py` 抽出来
主窗已 **2750 行**（项目硬上限 800 的 3.4 倍，属已登记技术债）。更新检查这三段
（`check_update_now` / `_on_update_checked` / `_check_update_silent`）是**内聚的一套**：
同一个信号、同一套"能不能弹模态"的判据、同一份 SHA256 传递约定，合计约 100 行。
按项目既有先例（`engine_factory` / `download_layout` / `settings_actions` / `batch_overview`）
搬到独立模块，主窗只留同名薄方法转调 —— **对外名字与行为完全不变**，既有测试
（`test_update_auto`、`test_g66_patch.TestUpdateCheckThreading`、
`test_g68_settings_ui` 的模态阻塞守卫）照常覆盖。

## 三条不能破的约定（都是踩过坑换来的）
1. **网络请求必须在工作线程**，worker 只 `emit`，不碰任何控件（G67-9）：
   原先在按钮回调里同步跑 `check_latest()`，它内部失败会 `sleep(2)` 重试，
   点击后界面最长冻结 2s+。
2. **弹模态前必须问 `win._can_show_modal()`**（G68-4）：窗口不可见时
   `QMessageBox.exec()` 会永久阻塞进程（实测挂死 7 分钟）。
3. **`update_checked` 信号保持 4 参数**：既有测试与跨线程用例按 4 参断言，
   SHA256 走 `win._update_sha256` 属性回传，不扩签名。
"""
from __future__ import annotations

import contextlib
import os
import threading

from ..i18n import tr
from ..util.hashfile import OUTCOME_UNREADABLE
from .theme import LogLevel


def _msgbox():
    """取"弹窗类"：**故意**用 `gcm.ui.main_window` 里的那个名字。

    原因（不是随手写的间接层）：全项目与全部既有守卫都按
    `mock.patch("gcm.ui.main_window.QMessageBox")` 这一个补丁点来屏蔽模态
    （见 `tests/test_g68_settings_ui`、`tests/test_update_auto`、`tests/test_manage_ui`）。
    本模块从 `main_window` 抽出来后，如果自己再 `from PyQt6.QtWidgets import QMessageBox`，
    那些补丁就会**静默失效** —— 表现是测试卡在真实模态里挂死（本轮实测过）。
    在运行期取名字可以同时满足：单一补丁点不变 + 本模块无循环导入。
    """
    from . import main_window as _mw
    return _mw.QMessageBox


def check_now(win) -> None:
    """手动检查更新：网络请求在工作线程，结果经 `update_checked` 回 GUI 线程弹窗。"""
    if getattr(win, "_update_checking", False):
        return  # 防连点：worker 未回前不重复发起
    win._update_checking = True
    try:
        win.statusBar().showMessage(tr("正在检查更新…"), 3000)
    except Exception:  # noqa: BLE001 —— 状态栏不可用不该拦住检查
        pass

    def _worker():
        digests: dict[str, str] = {}
        try:
            from ..app.updater import check_latest_with_sha
            # G76：带 sha256 的检查（`check_latest_with_sha` 此前零生产调用）
            # C6：digests_out 收 {资产名: sha256}，「校验我下载的文件」按所选资产取哈希
            has_new, ver, url, err, sha = check_latest_with_sha(digests_out=digests)
        except Exception as e:  # noqa: BLE001 —— 兜底成 err，绝不从线程抛出
            has_new, ver, url, err, sha = False, "", "", tr("检查更新失败：{e}").format(e=e), ""
        win._update_sha256 = str(sha or "")
        win._update_digests = dict(digests)
        # 跨线程 emit：Qt 自动走 QueuedConnection，槽在 GUI 线程执行
        win.update_checked.emit(bool(has_new), str(ver or ""), str(url or ""), str(err or ""))

    threading.Thread(target=_worker, daemon=True, name="gcm-update-check").start()


def on_checked(win, has_new: bool, ver: str, url: str, err: str,
               sha: str | None = None) -> None:
    """`update_checked` 槽（GUI 线程）：弹窗 + 需要时打开下载页；附 SHA256 校对行。"""
    # 复位放在**任何可能抛异常的动作之前**：这个标志一旦漏复位，"检查更新"按钮
    # 就永久失效且用户零提示（原实现里它也是函数第一条语句）。
    win._update_checking = False
    from .main_window import _fmt_dt  # 延迟导入：避免 main_window ↔ update_flow 循环

    if sha is None:
        sha = str(getattr(win, "_update_sha256", "") or "")
    win._update_sha256 = ""  # 一次性：不要污染下一次检查的提示
    digests = getattr(win, "_update_digests", None) or {}
    win._update_digests = {}  # 一次性：同 _update_sha256，下一次检查重新收
    # G80-B4-2：把最近一次拿到的发布方校验值**留存**（不清空），供「校验我下载的文件」使用。
    # 上面那个一次性的属性是为了不让旧 sha 出现在下一次提示里，但校验入口需要它。
    if sha:
        win._last_release_sha = sha
    if digests:
        win._last_release_digests = dict(digests)
    from .. import __version__
    msg = (err or (tr("发现新版本 {v}，可到设置页下载").format(v=ver) if has_new
                   else tr("已是最新版本（{v}）").format(v=__version__)))
    if not win._can_show_modal():
        # 没有可见窗口 → 不弹模态（会永久阻塞），改为写日志留痕
        try:
            win._emit_log(_fmt_dt(), LogLevel.INFO, tr("检查更新：{m}").format(m=msg))
        except Exception:  # noqa: BLE001 —— 日志失败不该让检查流程崩
            pass
        return
    try:
        # `_msgbox()` 也在 try 内：万一 main_window 的 QMessageBox 被改动/移除，
        # 异常要走下面的降级分支，而不是从槽里冒出去让用户什么都看不到。
        mb = _msgbox()
        if err:
            mb.information(win, tr("检查更新"), err)
        elif has_new:
            extra = ""
            if sha:
                extra = ("\n\n" + tr("发布方公布的 SHA256：\n{sha}\n"
                         "（下载后可用 `certutil -hashfile <文件> SHA256` 核对）").format(sha=sha))
            ret = mb.question(
                win, tr("发现新版本"),
                tr("当前版本 {cur}，最新版本 {new}。\n是否打开下载页面？{extra}").format(cur=__version__, new=ver, extra=extra),
                mb.StandardButton.Yes | mb.StandardButton.No)
            if ret == mb.StandardButton.Yes and url:
                import webbrowser
                webbrowser.open(url)
        else:
            mb.information(win, tr("检查更新"), tr("已是最新版本（{v}）").format(v=__version__))
    except Exception as e:  # noqa: BLE001 —— 弹窗失败只能降级成再弹一次提示
        mb.information(win, tr("检查更新"), tr("检查更新失败：{e}").format(e=e))


def expected_sha_for_file(path: str, digests: dict | None, fallback: str = "") -> str:
    """「校验我下载的文件」按所选文件挑发布方 sha256。

    C6：Release body 首个 64 位 hex 是 exe 的，选 portable.zip 时拿它比对必然“不一致”。
    优先级：同名资产（大小写不敏感）→ 同扩展名资产（浏览器重复下载会改名成
    `foo (1).zip`）→ fallback（body 首个 sha256，旧行为兜底）。
    """
    base = os.path.basename(str(path)).lower()
    by_name = {str(k).lower(): str(v) for k, v in (digests or {}).items() if v}
    if base in by_name:
        return by_name[base]
    for ext in (".zip", ".exe"):
        if base.endswith(ext):
            hit = next((v for k, v in sorted(by_name.items()) if k.endswith(ext)), "")
            if hit:
                return hit
    return str(fallback or "").strip()


def verify_downloaded_file(win) -> None:
    """校验用户下载的安装包，哈希计算在后台线程执行。

    为什么值得做：更新提示里一直让用户自己 `certutil -hashfile` 手抄比对 ——
    对目标用户（小白）等于没做。这里把「选文件 → 算 sha256 → 比对 → 给结论」收敛成一步，
    并且**没有基准值时明确说无法比对**，不假装成功。
    """
    from PyQt6.QtWidgets import QFileDialog

    if getattr(win, "_verify_file_running", False):
        return
    fallback = str(getattr(win, "_last_release_sha", "") or "").strip()
    digests = getattr(win, "_last_release_digests", None) or {}
    if not fallback and not digests:
        # 没有发布方校验值时不弹文件选择器，直接说清怎么拿到基准值
        _msgbox().information(
            win, tr("校验下载的文件"),
            tr("还没有拿到发布方公布的 SHA256。\n"
               "请先点「检查更新」——拿到版本信息后，这里才有可比对的基准值。"))
        return
    path, _ = QFileDialog.getOpenFileName(
        win, tr("选择下载的安装包"), "", tr("安装包 (*.exe *.zip);;所有文件 (*)"))
    if not path:
        return
    expected = expected_sha_for_file(path, digests, fallback)

    win._verify_file_running = True
    with contextlib.suppress(Exception):
        getattr(win, "btn_verify_file", None).setEnabled(False)
    with contextlib.suppress(Exception):
        win.statusBar().showMessage(tr("正在校验下载的文件…"))

    def _worker():
        from ..util.hashfile import verify_by_sha256

        actual, outcome = "", OUTCOME_UNREADABLE
        with contextlib.suppress(Exception):
            _ok, actual, outcome = verify_by_sha256(path, expected)
        with contextlib.suppress(RuntimeError):
            win.file_verify_checked.emit(str(actual), str(outcome), expected)

    try:
        threading.Thread(
            target=_worker, daemon=True, name="gcm-verify-download").start()
    except Exception as e:  # noqa: BLE001 —— 线程启动失败必须恢复入口
        win._verify_file_running = False
        with contextlib.suppress(Exception):
            getattr(win, "btn_verify_file", None).setEnabled(True)
        with contextlib.suppress(Exception):
            win.statusBar().clearMessage()
        _msgbox().warning(
            win, tr("校验下载的文件"),
            tr("无法启动文件校验：{e}").format(e=e))


def on_file_verified(win, actual: str, outcome: str, expected: str) -> None:
    """后台哈希完成槽（GUI 线程）：先恢复入口，再展示校验结论。"""
    from ..util.hashfile import (
        OUTCOME_MATCH,
        OUTCOME_MISMATCH,
        OUTCOME_UNREADABLE,
    )

    win._verify_file_running = False
    with contextlib.suppress(Exception):
        getattr(win, "btn_verify_file", None).setEnabled(True)
    with contextlib.suppress(Exception):
        win.statusBar().clearMessage()

    if not win._can_show_modal():
        with contextlib.suppress(Exception):
            from .main_window import _fmt_dt
            if outcome == OUTCOME_MATCH:
                text = tr("校验通过。SHA256：{v}").format(v=actual)
            elif outcome == OUTCOME_MISMATCH:
                text = tr("校验不通过：期望 {exp}，实际 {act}").format(
                    exp=expected, act=actual)
            else:
                text = tr("文件校验无法完成")
            win._emit_log(_fmt_dt(), LogLevel.WARN
                          if outcome != OUTCOME_MATCH else LogLevel.INFO, text)
        return

    if outcome == OUTCOME_MATCH:
        _msgbox().information(win, tr("校验通过"),
                              tr("文件与发布方公布值一致。\nSHA256：{v}").format(v=actual))
    elif outcome == OUTCOME_MISMATCH:
        _msgbox().warning(
            win, tr("校验不通过"),
            tr("文件与发布方公布值【不一致】，请勿安装。\n\n"
               "期望：{exp}\n实际：{act}\n\n"
               "可能原因：下载不完整、代理/镜像篡改、或下到了别的版本。建议重新从 Release 页面下载。").format(
                exp=expected, act=actual))
    elif outcome == OUTCOME_UNREADABLE:
        _msgbox().warning(win, tr("无法读取"), tr("这个文件读不了（可能被杀毒软件占用或权限不足）。"))
    else:  # 防御性：理论上到不了（no_baseline 已在前面拦住）
        _msgbox().information(win, tr("无法比对"), tr("没有基准校验值。"))


def check_silent(win) -> None:
    """启动后静默检查：不阻塞、不弹窗；失败留痕、有新版本写日志 + 托盘提示。

    **为什么必须用 worker 线程**（G67-9 的历史）：原实现由
    `QTimer.singleShot(2500, ...)` 在 **GUI 线程**里直接查 GitHub，
    实测弱网下窗口冻结数秒、拖动/重绘全停。现在网络在 `_worker` 里，
    只 `emit` 回 GUI 线程 —— 谁想把它挪回主线程，先看这条。
    """
    from .main_window import _fmt_dt  # 延迟导入：避免循环

    def _worker():
        try:
            from .. import __version__
            from ..app import background_jobs as _bj
            from ..app.updater import check_latest
            has_new, ver, url, err = check_latest()
            if err:
                # G80-B7-1：失败也要在后台任务面板里可见（否则用户只看到"从没检查过"）
                _bj.notify_run(_bj.JOB_AUTO_UPDATE, error=err)
                # G21-3：静默检查失败必须留痕（结构化 app.log），不再无痕
                try:
                    from ..app.applog import warn as _log_warn
                    _log_warn(f"check_update|silent_fail|{err}",
                              win.data_dir / "app.log")
                except Exception:  # noqa: BLE001 —— 日志不可用不该影响启动
                    pass
                return
            _bj.notify_run(_bj.JOB_AUTO_UPDATE,
                           result=(tr("发现新版本 {v}").format(v=ver) if has_new
                                   else tr("已是最新")))
            if has_new:
                # G67-9：**工作线程内只能走 emit 桥**，不得直接调 _emit_log
                win.emit_log_from_worker(
                    _fmt_dt(), LogLevel.INFO,
                    tr("发现新版本 {v}（当前 {cur}），可到设置页检查更新。").format(
                        v=ver, cur=__version__))
                try:
                    if getattr(win, "tray", None) is not None:
                        win.tray.notify(tr("Git-clone-Max 有新版本"),
                                        tr("最新 {v}，可下载更新").format(v=ver))
                except Exception:  # noqa: BLE001 —— 托盘不可用不该影响检查结果
                    pass
        except Exception:  # noqa: BLE001 —— 静默检查绝不把异常抛到线程外
            pass

    threading.Thread(target=_worker, daemon=True, name="gcm-update-silent").start()


__all__ = ["check_now", "on_checked", "expected_sha_for_file",
           "verify_downloaded_file", "on_file_verified", "check_silent"]
