# 校验下载的安装包时按所选文件的 Release digest 比对（选 portable.zip 不再拿 exe 哈希）
更新检查额外收集最新 Release 每个资产的 API digest（sha256:<hex> 去前缀；digest 为 null 时回退 Release body 里同扩展名行的 sha256）；「校验我下载的文件」按所选文件名匹配同名资产 → 同扩展名资产（兼容浏览器改名 (1).zip）→ body 首个 sha256 兜底；ReleaseAsset 补 digest 字段
@verify tests.test_g44_url_updater（release_asset_digests / digests_out 6 例，含 fetcher=None 生产路径）+ tests.test_g80_verify_file（zip digest 回归 2 例、expected_sha_for_file 4 例、digests 留存 1 例、check_now 接线 1 例）+ tests.test_rev17_release_fetch（digest 解析 3 例）；真实 v9.27.2 Release：zip 旧逻辑 mismatch → 新逻辑 match
