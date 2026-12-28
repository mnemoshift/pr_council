import asyncio
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


def _init_repo(repo: Path) -> None:
    repo.mkdir()
    for args in (
        ("init", "-b", "main"),
        ("config", "user.name", "Test Dev"),
        ("config", "user.email", "dev@example.com"),
    ):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    (repo / "app.py").write_text("VALUE = 1\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "chore: init"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    (repo / "app.py").write_text("VALUE = 2\n")


async def _exercise_stdio_server(repo: Path) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "pr_council.mcp_server.server", "--repo", str(repo)],
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            tools_resp = await session.list_tools()
            by_name = {t.name: t for t in tools_resp.tools}
            assert set(by_name) == {
                "get_repo_context",
                "get_diff",
                "get_recent_commits",
                "run_lint_check",
            }
            assert all(t.annotations and t.annotations.read_only_hint for t in by_name.values())

            ctx_res = await session.call_tool("get_repo_context", {})
            assert ctx_res.is_error is not True
            assert ctx_res.structured_content is not None
            assert ctx_res.structured_content["mode"] == "working_tree"
            assert ctx_res.structured_content["changed_files"][0]["path"] == "app.py"

            err_res = await session.call_tool("get_diff", {"file_path": "../secret.txt"})
            assert err_res.is_error is True


def test_mcp_server_stdio_roundtrip(tmp_path: Path) -> None:
    repo = tmp_path / "mcp-repo"
    _init_repo(repo)
    asyncio.run(_exercise_stdio_server(repo))