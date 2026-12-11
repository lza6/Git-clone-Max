"""Rev25（DS-1）：auto 主题必须优先响应系统高对比度偏好。

背景（2026-12-01 外部实践 backlog C2）：`theme="auto"` 此前只读系统深浅色，
系统开启高对比后出现「系统控件高对比、自绘控件普通」两套视觉。修法单点：
`theme.resolve_theme_name` 增加 contrast 输入；Qt 6.10+ 的
`QStyleHints.accessibility().contrastPreference()` 提供偏好（PyQt6 6.11 把
`contrastPreferenceChanged` 以 builtin method 形式暴露、不是 pyqtSignal，不可 connect），
窗口在激活时重查并重刷。
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestResolveThemeContrast(unittest.TestCase):
    def test_manual_theme_wins_over_system_contrast(self) -> None:
        from PyQt6.QtCore import Qt
        from gcm.ui.theme import resolve_theme_name
        high = Qt.ContrastPreference.HighContrast
        self.assertEqual(resolve_theme_name("light", contrast=high), "light")
        self.assertEqual(resolve_theme_name("nord", scheme="dark", contrast="HighContrast"), "nord")
        self.assertEqual(resolve_theme_name("hc", contrast="NoPreference"), "hc")

    def test_auto_high_contrast_maps_to_hc(self) -> None:
        from PyQt6.QtCore import Qt
        from gcm.ui.theme import resolve_theme_name
        self.assertEqual(
            resolve_theme_name("auto", scheme="dark",
                               contrast=Qt.ContrastPreference.HighContrast), "hc")
        self.assertEqual(resolve_theme_name("auto", contrast="HighContrast"), "hc")

    def test_auto_without_contrast_keeps_light_dark(self) -> None:
        from PyQt6.QtCore import Qt
        from gcm.ui.theme import resolve_theme_name
        self.assertEqual(
            resolve_theme_name("auto", scheme="light",
                               contrast=Qt.ContrastPreference.NoPreference), "light")
        self.assertEqual(
            resolve_theme_name("auto", scheme="dark",
                               contrast=Qt.ContrastPreference.NoPreference), "deep")

    def test_injected_scheme_does_not_probe_system_contrast(self) -> None:
        """注入了 scheme 的纯逻辑测试不得依赖真实机器对比度（防高对比机器翻红）。"""
        from gcm.ui import theme
        with mock.patch.object(theme, "system_contrast_preference") as probe:
            self.assertEqual(theme.resolve_theme_name("auto", scheme="dark"), "deep")
        probe.assert_not_called()

    def test_probe_failure_keeps_previous_behavior(self) -> None:
        from gcm.ui.theme import resolve_theme_name
        with mock.patch("gcm.ui.theme.system_contrast_preference", return_value=None):
            self.assertEqual(resolve_theme_name("auto", scheme="dark"), "deep")


class TestSystemContrastProbe(unittest.TestCase):
    def test_probe_returns_none_without_app(self) -> None:
        from gcm.ui import theme as th
        fake = mock.Mock()
        fake.styleHints.return_value = None
        self.assertIsNone(th.system_contrast_preference(fake))

    def test_probe_reads_accessibility_preference(self) -> None:
        from gcm.ui import theme as th
        acc = mock.Mock()
        acc.contrastPreference.return_value = "HighContrast"
        hints = mock.Mock()
        hints.accessibility.return_value = acc
        fake = mock.Mock()
        fake.styleHints.return_value = hints
        self.assertEqual(th.system_contrast_preference(fake), "HighContrast")

    def test_probe_returns_none_when_accessibility_missing(self) -> None:
        """无 accessibility()（旧 Qt/异平台）时静默返回 None，不影响既有深浅色逻辑。"""
        from gcm.ui import theme as th
        fake = mock.Mock()
        fake.styleHints.return_value = object()  # 没有 accessibility 属性
        self.assertIsNone(th.system_contrast_preference(fake))


class TestThemedQssFollowsContrast(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PyQt6.QtWidgets import QApplication
        cls._app = QApplication.instance() or QApplication([])

    def _make_window(self, theme_name: str = "auto"):
        from gcm.db.settings import SettingsStore
        from gcm.ui.main_window import MainWindow
        tmp = Path(tempfile.mkdtemp())
        store = SettingsStore(tmp / "settings.json")
        s = store.load()
        s.first_run_done = True
        s.checklist_prompted = True
        s.animations = False
        s.theme = theme_name
        store.save(s)
        return MainWindow(data_dir=tmp)

    def test_auto_qss_applies_hc_and_manual_theme_stays(self) -> None:
        from PyQt6.QtCore import Qt
        from gcm.ui import theme as th

        old_theme, old_accent = th.current_theme(), th.current_accent()
        win = None
        try:
            with mock.patch("gcm.ui.theme.system_contrast_preference",
                            return_value=Qt.ContrastPreference.HighContrast):
                win = self._make_window("auto")
                win._themed_qss()
                self.assertEqual(th.current_theme(), "hc")
                self.assertEqual(th.current_palette()["bg"].lower(), "#000000")
                # 手动主题不被系统高对比覆盖
                win.settings.theme = "nord"
                win._themed_qss()
                self.assertEqual(th.current_theme(), "nord")
        finally:
            if win is not None:
                try:
                    win.close()
                    win.deleteLater()
                except Exception:
                    pass
            th.apply_theme(old_theme)
            th.apply_accent_preset(old_accent)

    def test_activation_rechecks_contrast_and_switches(self) -> None:
        """对比度变化靠窗口激活重查兜底（PyQt6 6.11 的信号是 builtin method，不可 connect）。

        两段都注入全部探测输入：非 Windows/offscreen 上 colorScheme 为 Unknown、
        注册表兜底返回 None —— 不注入会让断言依赖宿主平台（三平台 CI 必红一平台）。
        """
        from PyQt6.QtCore import QEvent, Qt
        from gcm.ui import theme as th

        old_theme, old_accent = th.current_theme(), th.current_accent()
        win = self._make_window("auto")
        try:
            with mock.patch("gcm.ui.theme.system_contrast_preference",
                            return_value=Qt.ContrastPreference.HighContrast), \
                    mock.patch("gcm.app.system_theme.detect_system_light_theme",
                               return_value=False):
                win._last_theme_probe = 0.0  # 绕过 1s 激活节流
                win.changeEvent(QEvent(QEvent.Type.ActivationChange))
                self.assertEqual(th.current_theme(), "hc")
            with mock.patch("gcm.ui.theme.system_contrast_preference",
                            return_value=Qt.ContrastPreference.NoPreference), \
                    mock.patch("gcm.app.system_theme.detect_system_light_theme",
                               return_value=False):
                win._last_theme_probe = 0.0
                win.changeEvent(QEvent(QEvent.Type.ActivationChange))
                self.assertEqual(th.current_theme(), "deep")
        finally:
            try:
                win.close()
                win.deleteLater()
            except Exception:
                pass
            th.apply_theme(old_theme)
            th.apply_accent_preset(old_accent)


if __name__ == "__main__":
    unittest.main()
