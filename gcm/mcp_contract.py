"""MCP wire 契约常量与结果构造（B5）。

独立成模块的原因：`mcp_server.py` 贴近 800 行硬上限（CLAUDE.md §3），
协议版本、outputSchema 与 CallToolResult 构造属于「线格式」而非服务逻辑。

- 版本协商：initialize 握手时代，位次=偏好序，首个为最新。
  2025-06-18 引入 structured tool output（outputSchema + structuredContent），
  2025-03-26 是为老客户端保留的回声版本。
  2026-07-28 是**破坏性**无状态改版（删除 initialize、要求 server/discover +
  resultType + per-request _meta）：dual-era 模式单独立项，触发条件见
  docs/plans/agent-backlog-20261130.md；在没有任何在用的 modern 客户端可实测前
  不实现（项目原则：不为未验证需求写代码）。
- outputSchema 只声明可长期承诺的形状（键/类型），行内容仍以 --json 契约为
  唯一事实源 —— 不在 schema 里复制列定义。
"""
from __future__ import annotations

import json
from typing import Any

from .util.redact import redact

#: initialize 版本协商的支持列表（偏好序，首个为最新）。
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26")

REPOS_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "count": {"type": "integer"},
        "repos": {"type": "array", "items": {"type": "object"}},
    },
    "required": ["count", "repos"],
}
STATUS_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "status": {
            "type": "object",
            "properties": {
                "total_repos": {"type": "integer"},
                "total_syncs": {"type": "integer"},
                "success_syncs": {"type": "integer"},
                "failed_syncs": {"type": "integer"},
                "by_host": {"type": "object"},
            },
            "required": ["total_repos", "total_syncs",
                         "success_syncs", "failed_syncs"],
        }
    },
    "required": ["status"],
}


def tool_result(payload: dict[str, Any], structured: bool = False) -> dict[str, Any]:
    """构造 tools/call 的结果体：补 `content` 文本，既有顶层字段原位保留。

    MCP `CallToolResult` 的 `content` 是规范必填字段；声明了 outputSchema
    的工具（structured=True）额外返回 `structuredContent` —— 与 content 里的
    序列化 JSON 同源双写（规范本身如此建议，两处不会漂移）。
    """
    text = redact(json.dumps(payload, ensure_ascii=False, indent=2))
    res: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    res.update(payload)
    if structured:
        res["structuredContent"] = payload
    return res
