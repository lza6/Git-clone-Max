# 全量审计修复批：队列单批/断点预检/分类链/DB 时间戳/空仓库复活等 28 项
P1×1：定时队列单 tick 连发导致前批被 discard 静默取消。P2：取消/失败记录被当已完成永久钉死；404 触发全 host 退避；大小写重复并发写同目录；403/404 被洗成可重试网络错误且 prune 永不命中；release 下载末次失败吞错产出截断文件；元数据导入无回滚且不剥凭据；last_sync_at 从不更新致陈旧度告警失效；treeless 合并缺 env 误报冲突；降级克隆跳过子模块；归档超时死参数/相对路径丢失；MCP 非对象帧打死通道；--cli 非首位失效；HTTP Content-Length 负值挂线程；撤销按钮不执行；重投漏 end_bulk；并发标签回退；睡眠定时器引用环等。详见 docs/reports/rev24-audit-20261130.md
@verify tests/test_rev24_fixes（32 例，含真实 git E2E）+ 各模块既有回归全部复跑
