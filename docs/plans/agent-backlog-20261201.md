# Agent 管理 Agent · 外部实践扫描 backlog（2026-12-01）

> **backlog 只是候选，未经主控评估不执行。** 前轮 `agent-backlog-20261130.md` 已登记项不重复
> （B1/B3 已随 v9.26.0 交付；B7 签名判定归档；B5 同代升级已做、2026-07-28 挂起不变）。

## 采集元信息

| 项 | 值 |
|---|---|
| 来源 | explorer 子代理 1 轮（独立上下文；WebFetch 10 次，9 成功 1 丢弃） |
| 本地交叉验证 | Python 3.14.3 / SQLite 3.50.4 / PyQt6 6.11.0(Qt 6.11) / CI `python-version: '3.14'` 浮动 / requirements-build 钉 pyinstaller==6.22.3 |
| 一手来源 | docs.python.org/3.14/whatsnew · pyinstaller.org CHANGES · sqlite.org 3.45 release log · agents.md · doc.qt.io whatsnew69/610 · docs.github.com immutable-releases · modelcontextprotocol.io/specification |

## 候选与主控裁决

| ID | 候选 | 关键事实 | 裁决 |
|---|---|---|---|
| C1 | 本地 venv 对齐 CI 的 Python 3.14 补丁版本 | whatsnew 3.14：0–4 为增量循环 GC，**3.14.5 回退 3.13 分代 GC**；CI 浮动取最新补丁、本地 3.14.3 → 本地/CI 不同 GC 策略，而本项目历史崩溃根因正是循环 GC 时机 | **列入下个修复批次（P2，需用户可选执行）**：升级 .venv 后用 `TestG69_18NoMainWindowRefCycle` + 快集 + 100 次主窗建销循环验证。升级前到 python.org 下载页核对 3.14.5 实际可用性 |
| C2 | `auto` 主题跟随系统高对比度（Qt 6.10 `QAccessibilityHints.contrastPreference`） | 本机 PyQt6 6.11.0 绑定已存在（`NoPreference`）；`hc` 主题已有；缺口=auto 只读深浅色不读对比度 → 系统高对比下「系统控件高对比、自绘控件普通」两套视觉 | **已交付（2026-12-11，v9.27.0 / Rev25 DS-1）**：`theme.resolve_theme_name` 单点 + 窗口激活重查 + `tests/test_rev25_theme_contrast.py`（10 例）；仅余 Windows 真机高对比目检（归 cuz） |
| C3 | AGENTS.md 补 CLAUDE.md/.agent/rules.md 指针 | agents.md（Linux Foundation）已成跨 agent 标准；本仓 AGENTS.md 只有 beads 块，非 Claude agent 会漏读红线 | **本轮已执行（2026-12-01）**：托管块外追加「项目规则入口」节；`bd prime` 重生成后需复核指针存活 |

## 明确不建议（本轮评估后不做）

- SQLite JSONB / FTS5 tokendata：本地 sqlite 已 3.50.4 能力在手，但 repos.db 无 JSON 查询场景（JSON 全走外部原子写文件），不改变下一步动作。WAL2 官方页 404，未确认，丢弃。
- PyInstaller 升级/配置调整：已钉最新 6.22.3；onefile 收紧只影响 POSIX，v7 变更未到。
- Immutable Releases 后续（attestation 消费）：发布链已适配（draft→资产→发布）；attestation 无消费者；B7 签名已归档。
- Qt 其余新 API（moveToTrash/accessibleIdentifier/labelDrawingMode/setServiceLevel/invalidateFilter）：均无对应场景或与现有语义冲突。
- MCP 2026-07-28 / Skills over MCP / MCP Apps：破坏性无状态改版，触发条件（客户端实际发 `server/discover` 或 2025-06-18 被标 deprecated）未出现前不做。
- Windows 25H2：仅索引页无实质条目，按规则丢弃（下轮直接抓具体版本页）。

## 停止判定

本轮高价值增量已收敛为 3 条（1 条已执行、2 条入下一里程碑），无未评估新增项 —— 扫描循环收敛，不再开新轮。
