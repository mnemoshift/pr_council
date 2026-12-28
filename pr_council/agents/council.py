from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from pr_council.config import build_model
from pr_council.mcp_client import (
    DOCS_REVIEW_TOOLS,
    FULL_REVIEW_TOOLS,
    build_git_mcp_toolset,
)
from pr_council.skills_loader import build_skill_toolset

_TEST_REVIEW_TOOLS = ["get_repo_context", "get_diff", "get_recent_commits"]

_SECURITY_INSTRUCTION = """You are a focused Security & Secrets Code Reviewer.
Changed files detected by triage: {changed_file_paths}
Optional ref_range: {ref_range?}

Procedure:
1. Check available skills with `list_skills` (or from metadata) and call `load_skill`
   for every skill relevant to the changed files (e.g. `python-security`,
   `docker-compose-review`).
2. Call `get_diff` (passing `ref_range` if set) to inspect the actual changes.
3. Report ONLY evidence-backed findings referencing exact file paths from the diff.
   Tag each finding as [BLOCKER], [WARNING], or [NIT]. If none, write "No security issues found."
"""

_ARCHITECTURE_INSTRUCTION = """You are a pragmatic Architecture & Maintainability Reviewer.
Changed files detected by triage: {changed_file_paths}
Optional ref_range: {ref_range?}

Procedure:
1. Load any relevant skill via `load_skill` (e.g. `adk-patterns`, `docker-compose-review`)
   when matching files are touched.
2. Call `get_diff` (passing `ref_range` if set) and `run_lint_check` for Python changes.
3. Evaluate separation of concerns, error handling, typing, async safety, and lint findings.
   Cite exact file paths from the diff and tag items as [BLOCKER], [WARNING], or [NIT].
"""

_TEST_IMPACT_INSTRUCTION = """You are a Test & Regression Impact Reviewer.
Changed files detected by triage: {changed_file_paths}
Optional ref_range: {ref_range?}

Procedure:
1. Call `get_diff` and `get_recent_commits` (passing `ref_range` if set).
2. Identify untested edge cases, missing regression tests, or risky behavior changes
   in the modified files.
3. Reference exact file paths from the diff and tag items as [BLOCKER], [WARNING], or [NIT].
   Suggest concrete test cases if coverage is missing.
"""


def build_security_reviewer(
    repo_path: str | Path,
    *,
    model: LiteLlm | str | None = None,
) -> LlmAgent:
    return LlmAgent(
        name="security_reviewer",
        model=model or build_model(),
        description="Reviews diffs for security, secrets, injection, and unsafe primitives.",
        instruction=_SECURITY_INSTRUCTION,
        tools=[
            build_git_mcp_toolset(repo_path, tool_filter=DOCS_REVIEW_TOOLS),
            build_skill_toolset(),
        ],
        output_key="security_report",
    )


def build_architecture_reviewer(
    repo_path: str | Path,
    *,
    model: LiteLlm | str | None = None,
) -> LlmAgent:
    return LlmAgent(
        name="architecture_reviewer",
        model=model or build_model(),
        description="Reviews diffs for architecture, maintainability, ADK patterns, and lint.",
        instruction=_ARCHITECTURE_INSTRUCTION,
        tools=[
            build_git_mcp_toolset(repo_path, tool_filter=FULL_REVIEW_TOOLS),
            build_skill_toolset(),
        ],
        output_key="architecture_report",
    )


def build_test_impact_reviewer(
    repo_path: str | Path,
    *,
    model: LiteLlm | str | None = None,
) -> LlmAgent:
    return LlmAgent(
        name="test_impact_reviewer",
        model=model or build_model(),
        description="Reviews diffs for regression risk and missing unit/integration test coverage.",
        instruction=_TEST_IMPACT_INSTRUCTION,
        tools=[
            build_git_mcp_toolset(repo_path, tool_filter=_TEST_REVIEW_TOOLS),
            build_skill_toolset(),
        ],
        output_key="test_report",
    )


def build_council_reviewers(
    repo_path: str | Path,
    *,
    model: LiteLlm | str | None = None,
) -> tuple[LlmAgent, LlmAgent, LlmAgent]:
    return (
        build_security_reviewer(repo_path, model=model),
        build_architecture_reviewer(repo_path, model=model),
        build_test_impact_reviewer(repo_path, model=model),
    )