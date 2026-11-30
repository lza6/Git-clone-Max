# Windows 长路径仓库不再克隆失败（core.longpaths）
clone/降级链/submodule/merge/rebase 统一携带 -c core.longpaths=true；fetch/bare 镜像不检出文件，不加
@verify tests.test_rev24_fixes（命令接线 + Windows 深路径 file:// E2E：裸 clone 必败、service 必成）
