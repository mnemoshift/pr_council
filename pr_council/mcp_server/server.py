import argparse
import logging
import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from pr_council.mcp_server import git_ops
from pr_council.mcp_server.models import CommitInfo, DiffResult, LintResult, RepoContext

_READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def _configure_stderr_logging() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        stream=sys.stderr,
        format="%(levelname)s %(name)s: %(message)s",
    )


def create_server(repo_path: str | Path) -> MCPServer:
    resolved_repo = git_ops.resolve_repo_root(repo_path)
    mcp = MCPServer(
        name="git-inspector-mcp",
        instructions=(
            "Read-only Git and Ruff inspection server for PR and working-tree code reviews."
        ),
    )

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    def get_repo_context(ref_range: str | None = None) -> RepoContext:
        """Return branch, HEAD sha, inspection mode, and changed files with line stats."""
        return git_ops.get_repo_context(resolved_repo, ref_range=ref_range)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    def get_diff(
        ref_range: str | None = None,
        file_path: str | None = None,
        max_chars: int = 24_000,
    ) -> DiffResult:
        """Return unified diff for the whole change set or a single relative file_path."""
        return git_ops.get_diff(
            resolved_repo,
            ref_range=ref_range,
            file_path=file_path,
            max_chars=max_chars,
        )

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    def get_recent_commits(
        ref_range: str | None = None,
        limit: int = 10,
    ) -> list[CommitInfo]:
        """Return recent commit subjects and authors (scoped to ref_range when provided)."""
        return git_ops.get_recent_commits(resolved_repo, ref_range=ref_range, limit=limit)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    def run_lint_check(ref_range: str | None = None) -> LintResult:
        """Run ruff check only on modified, non-deleted Python files."""
        return git_ops.run_lint_check(resolved_repo, ref_range=ref_range)

    return mcp


def main() -> None:
    _configure_stderr_logging()
    parser = argparse.ArgumentParser(description="Read-only Git Inspector MCP Server (stdio).")
    parser.add_argument(
        "--repo",
        default=os.environ.get("PR_COUNCIL_REPO_PATH", "."),
        help="Path to the target Git repository (default: $PR_COUNCIL_REPO_PATH or cwd).",
    )
    args = parser.parse_args()

    server = create_server(args.repo)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()