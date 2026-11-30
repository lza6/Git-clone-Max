# 工具菜单新增「过滤进度…」命令，折叠态仍有可发现的进度过滤入口
复用 progress_panel.progress_filter（防抖链路不变）；输入框预填当前过滤词，留空确认即清除过滤
@verify tests.test_rev23_fixes（菜单项存在 + 端到端过滤生效 + 取消保持原状）
