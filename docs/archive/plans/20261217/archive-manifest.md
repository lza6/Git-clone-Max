# 归档清单 — 2026-12-17（参考的结果计划指南 全闭环归档）

- 归档时间：2026-12-17（v9.27.3 发布后收口）
- 归档依据：`.agent/skills/plan-doc-audit.md`（逐节审计 → 归档 → 删除）
- 文档性质：本路线（Phase A 只读分析 + Phase B 执行）的根目录状态源（受 `.gitignore` 根级规则 `/参考的结果计划指南.md` 排除；非产品文档）
- 全文规模：535 行 / 45,530 字节（归档副本：本目录 `归档-参考的结果计划指南.md`，sha256 `69f7518fc8b4ab9c3bcd9e067f3a0fde1f69a3b50bc14fb573efa3de7bfd02a8`）
- 删除原因：用户 2026-12-17 确认「请你删掉吧，你能做的都搞定了」——本路线中可自动执行/可代码闭环的项全部交付；剩余项均为 beads 跟踪的外部/人工/用户决策项（见下表「仍开放项」），不在本文档范围内。按规归档后删除，不再作为状态源。

## 逐节状态（复核结论）

| 节 | 声称 | 复核结论（证据） |
|---|---|---|
| Task Contract（A1–A6） | Phase A 只读分析 DONE，停在审批门 | 历史时点记录，已被 Phase B 取代（用户全量授权后执行） |
| Task Graph | B0 DONE；B1/B2 用户批准；B3/B4 部分 | **B1 DONE（v9.27.2）**、**B2 DONE（v9.27.2）**；B3 部分 DONE：`verify_downloaded_file` 线程化已交付（`tests/test_g80_verify_file.py` 25 例），其余 3 动作 → beads `5vj.3`（in_progress）；B4 部分 DONE：WP-204 文档收口 DONE，y94/13k/cuz → beads |
| Project Inventory / §1–§5 | Phase A 基线 v9.27.1 / 20dff8b / 46 工单 | 历史快照；当前事实源为 `workflow_status.md`（Rev27 节，v9.27.3，HEAD `2a2de15`） |
| Evidence Ledger（E01–E15） | Phase A 只读证据 | 历史快照；E13 已按 Rev27 回填（beads 51 项：45 closed / 5 open / 1 in_progress） |
| Decisions / Assumptions / Risks | 路线决策与风险 | 历史记录；无未闭环动作项 |
| Roadmap / Milestones（M0–M6） | M0–M4 完成；M5 部分；M6 未过 | M3/M4 PASS（v9.27.2）；M5 部分 PASS（`verify_downloaded_file` 线程化 + 25 例；真机 soak → `5vj.3`）；M6 → `y94` / `13k` / `cuz` |
| Implementation Batches / Validation Matrix | B1–B4 工作包 | WP-101 / WP-102 / WP-204 DONE；WP-203 部分（`5vj.3`）；WP-201 WAITING（`y94`）；WP-202 BLOCKED（`13k` / `cuz`） |
| Review Findings | 已修 P1/P2 + 等待/阻塞项 | P1 两项 FIXED（v9.27.2）；文档漂移 FIXED；参考库清册 只读结论不变；`y94` WAITING、`13k`/`cuz` BLOCKED（beads 跟踪） |
| §6 P0–P2 路线 / §7 实施方案 | 详细工作包 | 可执行项全部交付；未闭环项见上 |
| §8 实施授权状态 / §9 需要用户补充的信息 | 授权与待决策 | 授权内全部完成；待决策/人工项保持 beads 开放（`y94`、`13k`、`cuz`、`5vj.3`） |
| 最终结论 | 无 P0；P1 两项 + GUI 首动作交付 | 已随 v9.27.2 落地；Rev27（v9.27.3，`9eaad14`，Release 485518023）另交付 backlog C6（更新校验按资产 digest，beads `268` closed），已记入顶部 Rev27 回填行 |

## 仍开放项（不在本文档范围，均指向 beads）

| 工单 | 状态 | 性质 |
|---|---|---|
| `beads-planning-5vj.3` | in_progress | GUI 其余三动作线程化（数据目录迁移 / 立即清理历史 / 导入元数据）+ 文件校验真机 soak |
| `beads-planning-5vj` | open（P3 档案） | 审计遗留合集的外层档案 |
| `beads-planning-y94` | open | 许可证决策（GPLv3 / PyQt 商业授权 / PySide6 迁移），需用户拍板 |
| `beads-planning-13k` | open | 多显示器 / 拔屏 / 混合 DPI / 贴靠真机验收 |
| `beads-planning-cuz` | open | 撤销链真人点击 / NVDA 读屏 / 触摸屏验收 |
| `beads-planning-3lm` | open | windows-latest 快集 `test_themes` 间歇静默退出，根因未定位 |

## 归档内容

| 原路径 | 归档路径 | 类型 | 是否可删除 |
|---|---|---|---|
| `参考的结果计划指南.md`（仓库根，gitignored） | `docs/archive/plans/20261217/归档-参考的结果计划指南.md` | 路线状态源（Phase A/B） | **是**（用户确认；未闭环项均为 beads 跟踪的外部项） |

## 附带变更

- 无 `.gitignore` 变更（根级锚定规则 `/参考的结果计划指南.md` 已存在，归档副本位于 `docs/archive/` 可入库）。
- 历史引用（`docs/archive/plans/20261024|20261101|20261201` 等 manifest 与 `docs/archive/plans/20261211/` 内文本）保留不动，属历史事实。
- `workflow_status.md`（gitignored）注明本指南已归档删除。

## 回滚方式

恢复 = 将本目录 `归档-参考的结果计划指南.md` 复制回仓库根并改回原名 `参考的结果计划指南.md`；无需改任何代码或配置（该文件从未被产品代码引用；根目录规则已被 `.gitignore` 忽略，不会污染 git status）。
