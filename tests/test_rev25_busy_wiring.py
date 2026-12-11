"""Rev25（U-15 余量）：耗时入口必须有可见忙态且**一定会恢复**。

本文件只覆盖本轮新接线的四处（其余入口已由 busy()/自有 busy 标志覆盖）：
1. 网络诊断（`btn_diag`）—— 触发禁用、结果回 GUI 线程后恢复；
2. 镜像测速（`btn_mirror_probe`）—— 触发禁用、完成槽恢复；
3. 环境自检（`btn_selftest`）—— git 子进程执行期间按钮禁用，返回后恢复；
4. 诊断包对话框导出（`_btn_export`）—— 打包期间禁用。

恢复断言的写法：先证明「执行中确实被禁用」，再证明「结束后恢复」；
只断言结束状态会让「从未禁用」的实现混过去。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _wait_until(predicate, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    from PyQt6.QtTest import QTest
    while time.monotonic() < deadline:
        QTest.qWait(50)
        if predicate():
            return True
    return False


class TestBusyWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PyQt6.QtWidgets import QApplication
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        from gcm.db.settings import SettingsStore
        from gcm.ui.main_window import MainWindow
        self._tmp = Path(tempfile.mkdtemp())
        store = SettingsStore(self._tmp / "settings.json")
        s = store.load()
        s.first_run_done = True
        s.checklist_prompted = True
        s.animations = False
        store.save(s)
        self.win = MainWindow(data_dir=self._tmp)

    def tearDown(self) -> None:
        try:
            self.win.close()
            self.win.deleteLater()
        except Exception:
            pass

    def test_diag_disables_then_restores(self) -> None:
        gate = threading.Event()

        def _slow(*_a, **_k):
            gate.wait(5)
            return []

        with mock.patch("gcm.app.diag.run_env_diagnostics", side_effect=_slow), \
                mock.patch("gcm.app.diag.run_diagnostics", side_effect=_slow):
            try:
                self.win.settings_panel._run_diag()
                self.assertFalse(self.win.btn_diag.isEnabled(),
                                 "诊断触发后按钮必须立即禁用（可见忙态）")
            finally:
                gate.set()
        self.assertTrue(_wait_until(self.win.btn_diag.isEnabled),
                        "诊断结束后按钮必须恢复可用")

    def test_mirror_probe_disables_then_restores(self) -> None:
        gate = threading.Event()

        def _slow_rank(*_a, **_k):
            gate.wait(5)
            return []

        with mock.patch("gcm.app.mirrors.mirror_prefixes_for",
                        return_value=["https://mirror.example/"]), \
                mock.patch("gcm.app.mirror_probe.global_auth_header_configured",
                           return_value=False), \
                mock.patch("gcm.app.mirror_probe.rank_mirrors", side_effect=_slow_rank):
            try:
                self.win.settings_panel._probe_mirrors()
                self.assertFalse(self.win.btn_mirror_probe.isEnabled(),
                                 "测速触发后按钮必须立即禁用")
            finally:
                gate.set()
        self.assertTrue(_wait_until(self.win.btn_mirror_probe.isEnabled),
                        "测速结束后按钮必须恢复可用")

    def test_selftest_disables_during_git_probe_and_restores(self) -> None:
        seen: list[bool] = []

        def _fake_run(args, **_kw):
            if args[:2] == ["git", "--version"]:
                seen.append(self.win.btn_selftest.isEnabled())
            return subprocess.CompletedProcess(args, 0, stdout="git version 2.x\n", stderr="")

        with mock.patch.object(subprocess, "run", side_effect=_fake_run), \
                mock.patch("PyQt6.QtWidgets.QMessageBox.information", return_value=None):
            self.win._run_selftest(self._tmp / "selftest.log")
        self.assertEqual(seen, [False],
                         "git 子进程执行期间「自检环境」按钮必须禁用")
        self.assertTrue(self.win.btn_selftest.isEnabled(),
                        "自检结束后按钮必须恢复可用")

    def test_diag_dialog_export_busy(self) -> None:
        from gcm.ui.diag_dialog import DiagReportDialog
        dlg = DiagReportDialog("t", "body", data_dir=self._tmp)
        seen: list[bool] = []

        def _fake_bundle(path, **_kw):
            seen.append(dlg._btn_export.isEnabled())
            Path(path).write_text("zip", encoding="utf-8")
            return Path(path)

        with mock.patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName",
                        return_value=(str(self._tmp / "d.zip"), "")), \
                mock.patch("gcm.app.diag_bundle.build_diag_bundle",
                           side_effect=_fake_bundle), \
                mock.patch("PyQt6.QtWidgets.QMessageBox.information", return_value=None):
            dlg._on_export()
        self.assertEqual(seen, [False],
                         "打包诊断包期间导出按钮必须禁用")
        self.assertTrue(dlg._btn_export.isEnabled(),
                        "导出结束后按钮必须恢复可用")
        dlg.deleteLater()


if __name__ == "__main__":
    unittest.main()
