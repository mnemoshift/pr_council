from pathlib import Path

from google.adk.agents.context import Context
from google.adk.workflow import START, BaseNode, Edge, FunctionNode, JoinNode, Workflow

from pr_council.agents.council import build_council_reviewers
from pr_council.agents.docs_reviewer import build_docs_reviewer
from pr_council.agents.review_loop import build_evidence_critic, build_pr_synthesizer
from pr_council.review_gate import make_review_gate_node
from pr_council.triage import make_triage_node


def _empty_diff_response(ctx: Context) -> dict[str, object]:
    result = {
        "status": "no_changes",
        "summary": "No changes detected to review.",
        "changed_files": [],
    }
    ctx.state["final_report"] = result
    return result

def _finalize_report(ctx: Context) -> dict[str, object]:
    result = {
        "report": ctx.state.get("draft_report"),
        "iterations": ctx.state.get("review_iterations", 1),
        "critic_approved": ctx.state.get("critic_approved", False),
        "remaining_feedback": ctx.state.get("critic_feedback", ""),
    }
    ctx.state["final_report"] = result
    return result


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
    max_iterations: int = 2,
    docs_node: BaseNode | None = None,
    council_nodes: tuple[BaseNode, BaseNode, BaseNode] | None = None,
    synthesizer_node: BaseNode | None = None,
    critic_node: BaseNode | None = None,
) -> Workflow:
    triage_node = make_triage_node(repo_path, ref_range=ref_range)
    empty_node = FunctionNode(func=_empty_diff_response, name="empty_diff_response")
    docs_branch = docs_node or build_docs_reviewer(repo_path)
    sec_node, arch_node, test_node = council_nodes or build_council_reviewers(repo_path)
    join_node = JoinNode(name="join_reviews")
    synth_node = synthesizer_node or build_pr_synthesizer()
    crit_node = critic_node or build_evidence_critic()
    gate_node = make_review_gate_node(max_iterations=max_iterations)
    finalize_node = FunctionNode(func=_finalize_report, name="finalize_report")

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
            # Critic-Reviser loop with deterministic gate
            Edge(from_node=join_node, to_node=synth_node),
            Edge(from_node=synth_node, to_node=crit_node),
            Edge(from_node=crit_node, to_node=gate_node),
            Edge(from_node=gate_node, to_node=synth_node, route="revise"),
            Edge(from_node=gate_node, to_node=finalize_node, route="done"),
        ],
    )