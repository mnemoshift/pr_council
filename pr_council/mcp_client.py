import sys
from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp.client.stdio import StdioServerParameters

DOCS_REVIEW_TOOLS = ["get_repo_context", "get_diff"]
FULL_REVIEW_TOOLS = [
    "get_repo_context",
    "get_diff",
    "get_recent_commits",
    "run_lint_check",
]


def build_git_mcp_toolset(
    repo_path: str | Path,
    *,
    tool_filter: list[str] | None = None,
    timeout: float = 15.0,
) -> McpToolset:
    """Create an ADK McpToolset connected over stdio to git-inspector-mcp."""
    resolved = str(Path(repo_path).expanduser().resolve())
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "pr_council.mcp_server.server", "--repo", resolved],
    )
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=server_params,
            timeout=timeout,
        ),
        tool_filter=tool_filter,
        tool_list_cache_ttl_seconds=300.0,
    )