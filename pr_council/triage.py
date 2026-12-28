import asyncio
from pathlib import Path
from typing import Literal

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import FunctionNode

from pr_council.mcp_server import git_ops
from pr_council.mcp_server.models import ChangedFile

TriageRoute = Literal["empty", "docs_only", "code_change"]

_DOCS_EXTENSIONS = frozenset({".md", ".rst", ".txt"})
_DOCS_FILENAMES = frozenset(
    {"LICENSE", "LICENSE.md", "CHANGELOG", "CHANGELOG.md", ".gitignore"}
)


def is_doc_file(path: str) -> bool:
    p = Path(path)
    return p.name in _DOCS_FILENAMES or p.suffix.lower() in _DOCS_EXTENSIONS


def classify_changed_files(files: list[ChangedFile]) -> TriageRoute:
    if not files:
        return "empty"
    if all(is_doc_file(f.path) for f in files):
        return "docs_only"
    return "code_change"


def make_triage_node(
    repo_path: str | Path,
    ref_range: str | None = None,
) -> FunctionNode:
    resolved_repo = Path(repo_path).expanduser().resolve()

    async def triage_diff(ctx: Context) -> Event:
        repo_ctx = await asyncio.to_thread(
            git_ops.get_repo_context,
            resolved_repo,
            ref_range,
        )
        route = classify_changed_files(repo_ctx.changed_files)
        paths = [f.path for f in repo_ctx.changed_files]

        ctx.state["repo_context"] = repo_ctx.model_dump()
        ctx.state["changed_file_paths"] = paths
        ctx.state["triage_route"] = route
        ctx.state["ref_range"] = ref_range

        return Event(
            route=route,
            output={"route": route, "changed_files": paths},
        )

    return FunctionNode(func=triage_diff, name="triage_diff")