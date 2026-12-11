# 「跟随系统」主题优先响应系统高对比度（auto → hc）
Qt 6.10+ QStyleHints.accessibility().contrastPreference() 高对比时映射到 HC 主题；手动主题不受系统变化影响
PyQt6 6.11 未绑定 contrastPreferenceChanged：窗口激活时重查，解析结果未变则不重刷
@verify tests.test_rev25_theme_contrast（10 例）+ 快集
