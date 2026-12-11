# 计划文档归档 · 2026-12-11（Rev25.1 收口）

## 归档清单

| 文件 | 性质 | 执行状态 | 归档依据 |
|---|---|---|---|
| `四轨验收与深度审查执行计划-20261211.md` | 差距盘点 + 执行编排（计划模式产出） | **已执行完毕** | 四轨全部真实运行；两域复审完成并闭环；执行结果落在 `docs/验证记录-20261211.md` §7–§9 与 `evidence/` |

## 执行结果对照（原计划 → 实际）

| 计划项 | 实际结果 | 证据 |
|---|---|---|
| UI 截图逐张审阅 + 真实点击 | 17 项 QTest 点击全 PASS；40 张基线重定后 verify exit 0 | `evidence/ui-click-rev25.json`、`evidence/rev25-pixel-baseline.json` |
| 真实调用矩阵 | CLI 非法输入 exit 2；MCP stdio 三跳；HTTP/SSE 实调 | `evidence/rev25-quickstart.log` |
| dist exe 真实 E2E | 真克隆 + 二次更新 + 真下载 15,630,336B + GUI 建库，11/11 PASS | `evidence/exe-e2e-rev25.json` |
| 独立复审四域 | 完成 UI 与核心两域；核心修复轮复审 PASS | `evidence/code-review-rev25-ui.md`、`evidence/code-review-rev25-core.md`、`evidence/code-review-rev25-core-r2.md` |
| 像素基线定性 | 15/34 差异逐张归因（主题 token 演进 + 布局位移），重定后 verify 0 | `evidence/rev25-pixel-baseline.json` |

## 未随计划闭环的项（转入已知问题）

- 时间预算按单命令重算（5vj #4）→ 登记 9.27.2。
- 许可证选择（y94）、真机多显示器/读屏（13k/cuz）→ 仍由用户/硬件决定。

## 保留文件

`计划书/UI-跨分辨率性能与设计系统计划指南-20261211.md` 是用户明确要求放在 `计划书/` 的指南，
不属于本轮执行计划，未归档。本目录只保留本 manifest 与已执行计划原件。
