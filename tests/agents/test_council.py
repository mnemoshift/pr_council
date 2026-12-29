from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.skill_toolset import SkillToolset

from pr_council.agents.council import build_council_reviewers


def test_council_reviewers_have_distinct_output_keys_and_toolsets(sample_repo: Path) -> None:
    reviewers = build_council_reviewers(sample_repo, model="gemini-4-hydrogen")

    assert [r.name for r in reviewers] == [
        "security_reviewer",
        "architecture_reviewer",
        "test_impact_reviewer",
    ]
    assert {r.output_key for r in reviewers} == {
        "security_report",
        "architecture_report",
        "test_report",
    }
    for reviewer in reviewers:
        tool_types = {type(t) for t in reviewer.tools}
        assert McpToolset in tool_types
        assert SkillToolset in tool_types