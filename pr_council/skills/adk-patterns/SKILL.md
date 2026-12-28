---
name: adk-patterns
description: Architecture and reliability checklist for Google ADK 2.0 agents, workflows, and MCP integrations. Load when ADK agent/workflow/MCP files are modified.
---

# Google ADK 2.0 Checklist

Check modified ADK / MCP code specifically for:
1. **Event-loop blocking**: synchronous blocking I/O (`subprocess.run`, `time.sleep`, sync HTTP) called directly inside `async def` without `asyncio.to_thread(...)`.
2. **Resource cleanup**: `McpToolset` or `Runner` created without guaranteed `await close()` in a `finally` block.
3. **Least privilege**: `McpToolset` attached without `tool_filter` when an agent only needs a subset of tools.
4. **Bounded loops**: cyclic edges in `Workflow` without a deterministic iteration cap in `session.state`.
5. **Stdio hygiene**: `print()` or logging to `stdout` inside a `stdio` MCP server (must log to `stderr` only).