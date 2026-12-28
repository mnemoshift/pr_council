from pathlib import Path

from google.adk.agents.context import Context
from google.adk.workflow import START, BaseNode, Edge, FunctionNode, Workflow

from pr_council.agents.docs_reviewer import build_docs_reviewer
from pr_council.triage import make_triage_node


def _empty_diff_response(ctx: Context) -> dict[str, object]:
    result = {
        "status": "no_changes",
        "summary": "No changes detected to review.",
        "changed_files": [],
    }
    ctx.state["final_report"] = result
    return result

def make_placeholder_branch(branch_name: str) -> FunctionNode:
    def _run(ctx: Context) -> dict[str, object]:
        result = {
            "status": "placeholder",
            "branch": branch_name,
            "changed_files": ctx.state.get("changed_file_paths", []),
        }
        ctx.state["final_report"] = result
        return result

    return FunctionNode(func=_run, name=f"{branch_name}_placeholder")

def build_pr_council_workflow(
    repo_path: str | Path,
    *,
    ref_range: str | None = None,
    docs_node: BaseNode | None = None,
    code_node: BaseNode | None = None,
) -> Workflow:
    triage_node = make_triage_node(repo_path, ref_range=ref_range)
    empty_node = FunctionNode(func=_empty_diff_response, name="empty_diff_response")
    docs_branch = docs_node or build_docs_reviewer(repo_path)
    code_branch = code_node or make_placeholder_branch("code_review")

    return Workflow(
        name="pr_council_workflow",
        edges=[
            Edge(from_node=START, to_node=triage_node),
            Edge(from_node=triage_node, to_node=empty_node, route="empty"),
            Edge(from_node=triage_node, to_node=docs_branch, route="docs_only"),
            Edge(from_node=triage_node, to_node=code_branch, route="code_change"),
        ],
    )