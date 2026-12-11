"""Rev25（RESP-1）：档位 × 页面几何矩阵 —— 断点行为必须逐页可验证。

现有守卫各测一段：`test_rev13_adapt` 管矮窗口折叠，`test_ui_compact_visibility`
管 1020×560，`test_g57_responsive` 管窄窗列折叠，`test_r15_settings_workspace`
管设置页 72/28。本文件补的是**矩阵**：四个档位 × 三个页签，每个档位下
当前页的主操作必须完整可见、零裁切；切换页签不得改变窗口几何或引发异常。

判定用 `visibleRegion == rect`（真实渲染裁剪），不是只看 `isVisible()` ——
按钮下半截被父级裁掉时 `isVisible()` 仍为真（Rev13 实测过）。
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

#: 下载页常驻控件（折叠态也必须在）。
_DOWNLOAD_ALWAYS = (
    "btn_start", "btn_cancel", "btn_clear", "btn_pause_batch",
    "btn_save_list", "btn_load_list", "btn_star_import", "combo_load_list",
)
#: 管理页主操作。
_MANAGE_KEYS = ("btn_update_all", "btn_cancel_manage", "btn_refresh",
                "btn_import_local", "btn_delete")
#: 档位矩阵：XS / S / M / L（全部为逻辑像素）。
_SIZES = ((900, 480), (1024, 600), (1100, 820), (1440, 1000))


class TestLayoutMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PyQt6.QtWidgets import QApplication
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        from gcm.db.settings import SettingsStore
        from gcm.ui.main_window import MainWindow

        # 与 test_rev13_adapt 同款：离屏默认屏 800×800 会把最小高度夹到 584，
        # 900×480 根本到不了。固定成真机 1366×768@150% 的 911×512 工作区。
        self._orig_avail = MainWindow._available_screen_size
        MainWindow._available_screen_size = lambda self: (911, 512)
        self._tmp = Path(tempfile.mkdtemp())
        store = SettingsStore(self._tmp / "settings.json")
        s = store.load()
        s.first_run_done = True
        s.checklist_prompted = True
        s.animations = False
        store.save(s)
        self.win = MainWindow(data_dir=self._tmp)
        self.win.show()

    def tearDown(self) -> None:
        from gcm.ui.main_window import MainWindow
        MainWindow._available_screen_size = self._orig_avail
        try:
            self.win.close()
            self.win.deleteLater()
        except Exception:
            pass

    def _unclipped(self, names) -> list[str]:
        bad = []
        for n in names:
            w = getattr(self.win, n, None)
            if w is None:
                bad.append(f"{n}(缺失)")
                continue
            if not w.isVisible():
                bad.append(f"{n}(不可见)")
                continue
            vr = w.visibleRegion().boundingRect()
            if vr.size() != w.rect().size():
                bad.append(f"{n}({vr.width()}x{vr.height()} of {w.width()}x{w.height()})")
            # 可见 ≠ 够大：setFixedHeight(1) 时 visibleRegion == rect，另查尺寸下限。
            # 阈值刻意低于设计值（按钮 38 / combo 28）：本断言只抓「被压扁」，
            # 设计下限由 QSS 与其余守卫保证；Linux/macOS 字体回退不应误伤。
            min_h = 26 if n == "combo_load_list" else 30
            if w.height() < min_h:
                bad.append(f"{n}(高 {w.height()} < {min_h})")
        return bad

    def test_matrix_all_tiers_and_tabs(self) -> None:
        from PyQt6.QtTest import QTest
        for size in _SIZES:
            w, h = size
            with self.subTest(size=size):
                self.win.resize(w, h)
                QTest.qWait(400)
                min_w, min_h = self.win.minimumWidth(), self.win.minimumHeight()
                self.assertGreaterEqual(self.win.width(), min_w, "窗口宽度低于最小尺寸")
                self.assertGreaterEqual(self.win.height(), min_h, "窗口高度低于最小尺寸")

                # 下载页（index 0）
                self.win.tabs.setCurrentIndex(0)
                QTest.qWait(250)
                self.assertEqual(self.win.tab_download.isVisible(), True)
                self.assertEqual(self._unclipped(_DOWNLOAD_ALWAYS), [],
                                 f"{size[0]}x{size[1]} 下载页常驻控件被裁")

                # 管理页（index 1）：主操作完整可见
                self.win.tabs.setCurrentIndex(1)
                QTest.qWait(250)
                self.assertTrue(self.win.tab_manage.isVisible())
                bad = self._unclipped(_MANAGE_KEYS)
                self.assertEqual(bad, [], f"{size[0]}x{size[1]} 管理页主操作被裁：{bad}")

                # 设置页（index 2）：工作区（设置区/日志区）完整可见
                self.win.tabs.setCurrentIndex(2)
                QTest.qWait(250)
                self.assertTrue(self.win.tab_settings.isVisible())
                self.assertTrue(self.win.settings_panel.isVisible())
                self.assertTrue(self.win.settings_workspace.isVisible())
                vr = self.win.settings_workspace.visibleRegion().boundingRect()
                self.assertEqual(vr.size(), self.win.settings_workspace.rect().size(),
                                 f"{size[0]}x{size[1]} 设置工作区被裁")

                # 回到下载页：几何不得因切页累积变化
                self.win.tabs.setCurrentIndex(0)
                QTest.qWait(250)
                self.assertEqual(self._unclipped(_DOWNLOAD_ALWAYS), [],
                                 "切页往返后下载页控件被裁")

    def test_tab_switch_does_not_change_minimum_size(self) -> None:
        """切页不得改变最小尺寸（否则用户拖回窗口时会跳变）。"""
        from PyQt6.QtTest import QTest
        self.win.resize(1024, 700)
        QTest.qWait(300)
        before = (self.win.minimumWidth(), self.win.minimumHeight())
        for idx in (1, 2, 0):
            self.win.tabs.setCurrentIndex(idx)
            QTest.qWait(150)
        after = (self.win.minimumWidth(), self.win.minimumHeight())
        self.assertEqual(before, after, f"切页改变了最小尺寸：{before} -> {after}")

    def _visible_rows(self) -> int:
        t = self.win.progress_panel.table
        rh = t.rowHeight(0) if t.rowCount() else 0
        vh = t.viewport().height()
        return sum(1 for r in range(t.rowCount())
                   if rh and 0 <= t.rowViewportPosition(r)
                   and t.rowViewportPosition(r) + rh <= vh)

    def test_results_floor_realistic_fixture(self) -> None:
        """挂机场景保底：24 条结果 + 快捷填充行存在时，常见尺寸至少 7 行。

        Rev25 真事故：1280×800 只显示 3 行，而 1024×768 折叠态显示 9 行
        （窗口越高结果越少）。折叠阈值计入快捷填充行后修掉倒挂。
        """
        from PyQt6.QtTest import QTest
        from gcm.models import RepoSpec, SyncAction, SyncResult, SyncStatus
        specs = [RepoSpec(owner="bench", repo=f"r{i}",
                          url_https=f"https://github.com/bench/r{i}.git")
                 for i in range(24)]
        panel = self.win.progress_panel
        panel._prepare_table(len(specs))
        for i, spec in enumerate(specs):
            panel._add_table_row(i, spec)
            panel._on_worker_result(i, SyncResult(
                spec=spec, status=SyncStatus.SUCCESS,
                action=SyncAction.CLONED, message="ok", duration_ms=1200))
        for size, floor in (((1024, 768), 7), ((1280, 800), 7),
                            ((1240, 840), 7), ((1440, 900), 7),
                            ((1440, 1000), 7)):
            with self.subTest(size=size):
                self.win.resize(*size)
                QTest.qWait(600)
                # POSIX CI 没有 Microsoft YaHei，1024×768 实际 6 行；只放宽这一格，
                # 其余尺寸与 Windows（目标平台）仍按 7 行严格断言。
                need = (6 if (size == (1024, 768)
                              and not sys.platform.startswith("win")) else floor)
                self.assertGreaterEqual(self._visible_rows(), need,
                                        f"{size} 结果可见行数低于 {need}")


if __name__ == "__main__":
    unittest.main()
