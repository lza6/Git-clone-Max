# 发布 tag 会真正触发打包门禁
CI 监听 `v*` tag，仅运行 `packaging`；普通测试 job 继续响应 `main`、PR 与手动调度。
@verify tests.test_publish.TestReleaseWorkflowTriggers 3 例；tests.test_g80_winget_manifest 8 例
