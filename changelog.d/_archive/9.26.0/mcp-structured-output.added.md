# MCP 工具结构化输出与协议版本协商
initialize 支持 [2025-06-18, 2025-03-26] 回声协商；list_repos/search_repos/status 声明 outputSchema 并双写 structuredContent；所有工具结果补规范必填 content；空库 status 键名与真实库对齐；未知方法回 -32601（modern 客户端即时回退）
@verify tests.test_rev24_fixes.TestMcpB5 + tests.test_g56_mcp* 契约套（含 export_contract --check）
