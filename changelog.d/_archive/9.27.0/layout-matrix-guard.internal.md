# 新增档位×页面几何矩阵守卫与 500 条结果回灌基准
四档位（900×480/1024×600/1100×820/1440×1000）×三页签：visibleRegion、按钮高度、最小尺寸稳定
scripts/bench_result_flush.py 实测 p50 7.2ms / p95 12.2ms / max 44.6ms / over_100ms 0
@verify tests.test_rev25_layout_matrix（2 例）+ evidence/rev25-bench-result-flush.json
