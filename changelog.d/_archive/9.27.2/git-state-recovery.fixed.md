# 修复裸镜像与半成品仓库的同步状态
bare mirror 第二次同步会刷新 HEAD；无效 `.git` 残片可安全重建（探测超时/安全目录拒绝判为 unknown，绝不清理）；更新按仓库真实形态路由（bare/工作树不再被 mirror 开关带偏）；导入仓库缺少 upstream 时按 `origin/<branch>` 合并或 rebase。
@verify tests.test_core.TestGitStateRecovery 11 例；tests.test_g58_mirror_failover 58 例
