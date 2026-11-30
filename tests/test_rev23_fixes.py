"""Rev23 守卫：启动组两列网格（B4/U-3）+ 折叠态过滤入口（B5/U-2）。

背景（2026-11-30，`计划书/UIUX与前端架构审查计划-20261126.md` B4/B5 落地）：
1. U-3：「启动与后台运行」9 个复选框曾有 3 项整行 span，右列下方大片空白。
   B4 把全部复选框收进两列等宽网格 —— 这里锁住「组内复选框不得整行 span」，
   防止将来新增项再次把右列留空。
2. U-2：折叠态（<790px）下进度区工具行整行让位（Rev14 F1），过滤框不可见
   且无替代入口。B5 在「工具」菜单挂「过滤进度…」命令，复用同一个
   progress_filter（防抖链路不变）。

每条都有反向自检（守卫必须能红，`.agent/rules.md` §8）。
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# 项目铁律：直接构造 QWidget 的测试，模块级先建 QApplication
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QInputDialog,
    QTableWidgetItem,
)

_app = QApplication.instance() or QApplication([])

from gcm.db.repo_db import Database  # noqa: E402
from gcm.db.settings import SettingsStore  # noqa: E402
from gcm.ui.main_window import MainWindow  # noqa: E402

#: B4 后启动组的两列网格里必须全部落位的复选框（9 项，两列排满）
STARTUP_CHECKBOXES = (
    "ck_autostart", "ck_start_min", "ck_auto_clear", "ck_clipboard",
    "ck_finish_sound", "ck_animations", "ck_minimize_to_tray",
    "ck_prevent_sleep", "ck_sleep_after_batch",
)


def _checkbox_grid_violations(layout) -> list[str]:
    """返回启动组网格里「整行 span / 越界列」的复选框清单（空 = 合规）。

    独立成函数供反向自检复用：喂一个故意 span2 的布局，它必须报出问题。
    """
    problems: list[str] = []
    for i in range(layout.count()):
        item = layout.itemAt(i)
        widget = item.widget() if item is not None else None
        if not isinstance(widget, QCheckBox):
            continue
        row, col, _rowspan, colspan = layout.getItemPosition(i)
        if colspan != 1 or col not in (0, 1):
            problems.append(f"({row},{col}) span={colspan}: {widget.text()}")
    return problems


class _MainWindowCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.store = SettingsStore(self.tmp / "settings.json")
        self.w = MainWindow(data_dir=self.tmp, db=Database(self.tmp / "t.db"),
                            settings=self.store)

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestStartupGroupTwoColumnGrid(_MainWindowCase):
    """B4/U-3：9 个复选框全部落在两列网格内（无整行 span、无第三列）。"""

    def _startup_group(self) -> QGroupBox:
        for g in self.w.settings_groups:
            if "启动与后台运行" in g.title():
                return g
        self.fail("找不到「启动与后台运行」分组")

    def test_all_nine_checkboxes_inside_group(self):
        group = self._startup_group()
        for name in STARTUP_CHECKBOXES:
            ck = getattr(self.w, name, None)
            self.assertIsNotNone(ck, name)
            self.assertTrue(group.isAncestorOf(ck), f"{name} 不在启动组内")

    def test_no_checkbox_spans_full_row(self):
        group = self._startup_group()
        violations = _checkbox_grid_violations(group.layout())
        self.assertEqual(violations, [], f"复选框不得整行 span：{violations}")

    def test_no_duplicate_grid_cells(self):
        """每个 (row, col) 至多一个控件：防未来新增项与行列契约静默重叠。"""
        lay = self._startup_group().layout()
        seen: dict[tuple[int, int], str] = {}
        dups: list[str] = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            name = type(widget).__name__ if widget is not None else type(item.layout()).__name__
            row, col, rowspan, colspan = lay.getItemPosition(i)
            for r in range(row, row + rowspan):
                for c in range(col, col + colspan):
                    if (r, c) in seen:
                        dups.append(f"({r},{c}) {seen[(r, c)]} / {name}")
                    seen[(r, c)] = name
        self.assertEqual(dups, [], f"网格 cell 重叠：{dups}")

    def test_reverse_selfcheck_helper_detects_span(self):
        """反向自检：整行 span 的布局必须被辅助函数报出（否则守卫是假绿）。"""
        box = QGroupBox("x")
        lay = QGridLayout(box)
        lay.addWidget(QCheckBox("整行"), 0, 0, 1, 2)
        self.assertTrue(_checkbox_grid_violations(lay))


class TestMenuProgressFilter(_MainWindowCase):
    """B5/U-2：「工具」菜单的「过滤进度…」命令复用同一 progress_filter。"""

    def setUp(self):
        super().setUp()
        # 菜单断言用中文字面量：显式锁定语言，不依赖其他测试的 tearDown 复位
        from gcm.i18n import set_language
        set_language("zh")
        pp = self.w.progress_panel
        pp.table.setRowCount(2)
        pp.table.setItem(0, 0, QTableWidgetItem("alpha-repo"))
        pp.table.setItem(1, 0, QTableWidgetItem("beta-repo"))

    def _filter_action(self):
        for act in self.w.menuBar().actions():
            menu = act.menu()
            if menu is None or menu.title() != "工具(&T)":
                continue
            for a in menu.actions():
                if a.text() == "过滤进度…":
                    return a
        return None

    def test_tools_menu_has_filter_action(self):
        action = self._filter_action()
        self.assertIsNotNone(action, "「工具」菜单缺少「过滤进度…」")
        # _act 在目标方法缺失时会置灰并挂 tooltip —— 启用态证明槽真实存在
        self.assertTrue(action.isEnabled())

    def _row_hidden(self, name: str) -> bool:
        """按仓库名查行的隐藏状态（表格默认开启排序，行号与内容顺序无关）。"""
        pp = self.w.progress_panel
        for r in range(pp.table.rowCount()):
            it = pp.table.item(r, 0)
            if it is not None and it.text() == name:
                return pp.table.isRowHidden(r)
        self.fail(f"表格里找不到 {name}")

    def test_action_applies_filter_to_progress_table(self):
        with mock.patch.object(QInputDialog, "getText", return_value=("alpha", True)):
            self._filter_action().trigger()
        pp = self.w.progress_panel
        # 绕过 200ms 防抖直接应用（防抖链路本身由 G70 测试覆盖）
        pp._apply_pending_progress_filter()
        self.assertEqual(pp.progress_filter.text(), "alpha")
        self.assertFalse(self._row_hidden("alpha-repo"))
        self.assertTrue(self._row_hidden("beta-repo"))

    def test_cancel_keeps_previous_filter(self):
        self.w.progress_panel.progress_filter.setText("alpha")
        with mock.patch.object(QInputDialog, "getText", return_value=("", False)):
            self.w._prompt_progress_filter()
        self.assertEqual(self.w.progress_panel.progress_filter.text(), "alpha")

    def test_filter_works_while_tools_row_folded(self):
        """U-2 原始场景：折叠态工具行整行让位后，菜单命令仍能完成过滤。"""
        self.w.resize(1024, 700)
        self.w.show()
        self.w._apply_layout_mode()
        self.assertTrue(self.w._tools_folded)
        self.assertFalse(self.w.progress_panel._tools_row.isVisible())
        with mock.patch.object(QInputDialog, "getText", return_value=("beta", True)):
            self.w._prompt_progress_filter()
        self.w.progress_panel._apply_pending_progress_filter()
        self.assertTrue(self._row_hidden("alpha-repo"))
        self.assertFalse(self._row_hidden("beta-repo"))


if __name__ == "__main__":
    unittest.main()
