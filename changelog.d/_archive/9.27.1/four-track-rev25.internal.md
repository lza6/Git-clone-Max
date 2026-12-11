# 补齐四轨验收工具：UI 真点击、像素基线重定、截图夹具稳定
scripts/ui_click_acceptance.py（15 项真点击）；事件流时间戳冻结、RUNNING 与完成数不再自相矛盾；基线以肉眼确认后的当前 UI 重定（40 张）
@verify evidence/ui-click-rev25.json + update_ui_baseline --verify exit 0
