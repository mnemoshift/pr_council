import asyncio
import subprocess
from pathlib import Path
from typing import Any

from google.adk.runners import InMemoryRunner
from google.genai import types

from pr_council.workflow import build_pr_council_workflow, make_placeholder_branch


async def _run_workflow(repo: Path) -> dict[str, Any]:
    wf = build_pr_council_workflow(
        repo,
        docs_node=make_placeholder_branch("docs_review"),
        council_nodes=(
            make_placeholder_branch("security", state_key="security_report"),
            make_placeholder_branch("architecture", state_key="architecture_report"),
            make_placeholder_branch("test_impact", state_key="test_report"),
        ),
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


def test_routes_code_change_runs_parallel_council_and_joins(sample_repo: Path) -> None:
    (sample_repo / "README.md").write_text("# Docs\n")
    subprocess.run(["git", "add", "README.md"], cwd=sample_repo, check=True, capture_output=True)
    (sample_repo / "app.py").write_text("VALUE = 42\n")

    state = asyncio.run(_run_workflow(sample_repo))
    assert state["triage_route"] == "code_change"
    assert sorted(state["changed_file_paths"]) == ["README.md", "app.py"]
    assert state["security_report"]["branch"] == "security"
    assert state["architecture_report"]["branch"] == "architecture"
    assert state["test_report"]["branch"] == "test_impact"
    assert "## Security Review" in state["final_report"]
    assert "## Architecture Review" in state["final_report"]
    assert "## Test Impact Review" in state["final_report"]