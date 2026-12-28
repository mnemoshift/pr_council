from pathlib import Path

from google.adk.agents.context import Context
from google.adk.workflow import START, BaseNode, Edge, FunctionNode, JoinNode, Workflow

from pr_council.agents.council import build_council_reviewers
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

def _assemble_council_report(ctx: Context) -> str:
    sections = [
        "## Security Review\n" + str(ctx.state.get("security_report", "_No output._")),
        "## Architecture Review\n" + str(ctx.state.get("architecture_report", "_No output._")),
        "## Test Impact Review\n" + str(ctx.state.get("test_report", "_No output._")),
    ]
    report = "\n\n".join(sections)
    ctx.state["final_report"] = report
    return report

def make_placeholder_branch(branch_name: str, state_key: str = "final_report") -> FunctionNode:
    def _run(ctx: Context) -> dict[str, object]:
        result = {
            "status": "placeholder",
            "branch": branch_name,
            "changed_files": ctx.state.get("changed_file_paths", []),
        }
        ctx.state[state_key] = result
        return result

    return FunctionNode(func=_run, name=f"{branch_name}_placeholder")

def build_pr_council_workflow(
    repo_path: str | Path,
    *,
    ref_range: str | None = None,
    docs_node: BaseNode | None = None,
    council_nodes: tuple[BaseNode, BaseNode, BaseNode] | None = None,
    post_join_node: BaseNode | None = None,
) -> Workflow:
    triage_node = make_triage_node(repo_path, ref_range=ref_range)
    empty_node = FunctionNode(func=_empty_diff_response, name="empty_diff_response")
    docs_branch = docs_node or build_docs_reviewer(repo_path)
    # code_branch = code_node or make_placeholder_branch("code_review")
    
    sec_node, arch_node, test_node = council_nodes or build_council_reviewers(repo_path)
    join_node = JoinNode(name="join_reviews")
    after_join = post_join_node or FunctionNode(
        func=_assemble_council_report,
        name="assemble_council_report",
    )

    return Workflow(
        name="pr_council_workflow",
        edges=[
            Edge(from_node=START, to_node=triage_node),
            Edge(from_node=triage_node, to_node=empty_node, route="empty"),
            Edge(from_node=triage_node, to_node=docs_branch, route="docs_only"),
            # Fan-out: 3 parallel specialist reviewers
            Edge(from_node=triage_node, to_node=sec_node, route="code_change"),
            Edge(from_node=triage_node, to_node=arch_node, route="code_change"),
            Edge(from_node=triage_node, to_node=test_node, route="code_change"),
            # Fan-in: barrier waits for all 3 reviewers
            Edge(from_node=sec_node, to_node=join_node),
            Edge(from_node=arch_node, to_node=join_node),
            Edge(from_node=test_node, to_node=join_node),
            Edge(from_node=join_node, to_node=after_join),
        ],
    )