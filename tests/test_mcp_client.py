import asyncio
from pathlib import Path

from pr_council.mcp_client import DOCS_REVIEW_TOOLS, build_git_mcp_toolset


async def _load_filtered_tool_names(repo: Path) -> list[str]:
    toolset = build_git_mcp_toolset(repo, tool_filter=DOCS_REVIEW_TOOLS)
    try:
        tools = await toolset.get_tools()
        return sorted(tool.name for tool in tools)
    finally:
        await toolset.close()


def test_mcp_toolset_connects_and_applies_tool_filter(sample_repo: Path) -> None:
    names = asyncio.run(_load_filtered_tool_names(sample_repo))
    assert names == sorted(DOCS_REVIEW_TOOLS)