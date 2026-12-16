# 单仓时间预算覆盖完整同步链
克隆降级、镜像探测、更新、空仓恢复、子模块与合并共享同一个单调时钟截止点；剩余预算会裁剪命令与重试等待。
@verify tests.test_core.TestRepositoryBudget 16 例；tests.test_g58_mirror_failover 58 例；快速集全绿
