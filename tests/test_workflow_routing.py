import asyncio
import subprocess
from pathlib import Path
from typing import Any

from google.adk.agents.context import Context
from google.adk.runners import InMemoryRunner
from google.adk.workflow import BaseNode, FunctionNode
from google.genai import types

from pr_council.workflow import build_pr_council_workflow, make_placeholder_branch


def _make_stub_synthesizer(*, hallucinate_first: bool = False) -> FunctionNode:
    def _synth(ctx: Context) -> dict[str, Any]:
        attempt = int(ctx.state.get("review_iterations", 0)) + 1
        file_path = "ghost.py" if (hallucinate_first and attempt == 1) else "app.py"
        draft = {
            "verdict": "COMMENT",
            "summary": f"Synthesized draft #{attempt}",
            "pr_description": "## Summary\nUpdated app.py.",
            "findings": [
                {
                    "severity": "NIT",
                    "file_path": file_path,
                    "title": "Minor style",
                    "recommendation": "Keep constant uppercase.",
                }
            ],
        }
        ctx.state["draft_report"] = draft
        return draft

    return FunctionNode(func=_synth, name="stub_synthesizer")


def _make_stub_critic(*, always_revise: bool = False) -> FunctionNode:
    def _critic(ctx: Context) -> dict[str, Any]:
        verdict = (
            {
                "decision": "REVISE",
                "issues": ["Still needs more detail"],
                "feedback": "Expand summary.",
            }
            if always_revise
            else {"decision": "APPROVE", "issues": [], "feedback": ""}
        )
        ctx.state["critic_verdict"] = verdict
        return verdict

    return FunctionNode(func=_critic, name="stub_critic")


async def _run_workflow(
    repo: Path,
    *,
    max_iterations: int = 2,
    synthesizer_node: BaseNode | None = None,
    critic_node: BaseNode | None = None,
) -> dict[str, Any]:
    wf = build_pr_council_workflow(
        repo,
        max_iterations=max_iterations,
        docs_node=make_placeholder_branch("docs_review"),
        council_nodes=(
            make_placeholder_branch("security", state_key="security_report"),
            make_placeholder_branch("architecture", state_key="architecture_report"),
            make_placeholder_branch("test_impact", state_key="test_report"),
        ),
        synthesizer_node=synthesizer_node or _make_stub_synthesizer(),
        critic_node=critic_node or _make_stub_critic(),
    )
    runner = InMemoryRunner(agent=wf, app_name="pr_council_test")
    try:
        session = await runner.session_service.create_session(
            app_name="pr_council_test",
            user_id="tester",
        )
        async for _ in runner.run_async(
            user_id="tester",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Review changes")]),
        ):
            pass
        final = await runner.session_service.get_session(
            app_name="pr_council_test",
            user_id="tester",
            session_id=session.id,
        )
        assert final is not None
        return dict(final.state)
    finally:
        await runner.close()


def test_routes_empty_when_no_changes(sample_repo: Path) -> None:
    state = asyncio.run(_run_workflow(sample_repo))
    assert state["triage_route"] == "empty"
    assert state["final_report"]["status"] == "no_changes"


def test_routes_docs_only_for_markdown_changes(sample_repo: Path) -> None:
    (sample_repo / "README.md").write_text("# Updated docs\n")
    subprocess.run(["git", "add", "README.md"], cwd=sample_repo, check=True, capture_output=True)

    state = asyncio.run(_run_workflow(sample_repo))
    assert state["triage_route"] == "docs_only"
    assert state["changed_file_paths"] == ["README.md"]
    assert state["final_report"]["branch"] == "docs_review"


def test_critic_loop_catches_hallucinated_path_and_approves_on_retry(sample_repo: Path) -> None:
    (sample_repo / "app.py").write_text("VALUE = 42\n")

    state = asyncio.run(
        _run_workflow(
            sample_repo,
            max_iterations=2,
            synthesizer_node=_make_stub_synthesizer(hallucinate_first=True),
            critic_node=_make_stub_critic(always_revise=False),
        )
    )
    assert state["triage_route"] == "code_change"
    assert state["final_report"]["iterations"] == 2
    assert state["final_report"]["critic_approved"] is True
    assert state["final_report"]["report"]["findings"][0]["file_path"] == "app.py"


def test_critic_loop_stops_at_max_iterations(sample_repo: Path) -> None:
    (sample_repo / "app.py").write_text("VALUE = 42\n")

    state = asyncio.run(
        _run_workflow(
            sample_repo,
            max_iterations=2,
            synthesizer_node=_make_stub_synthesizer(hallucinate_first=False),
            critic_node=_make_stub_critic(always_revise=True),
        )
    )
    assert state["final_report"]["iterations"] == 2
    assert state["final_report"]["critic_approved"] is False
    assert "Still needs more detail" in state["final_report"]["remaining_feedback"]