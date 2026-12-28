import asyncio

from pr_council.skills_loader import build_skill_toolset, load_council_skills


def test_loads_all_council_skills() -> None:
    skills = load_council_skills()
    names = {s.name for s in skills}
    assert names == {"python-security", "docker-compose-review", "adk-patterns"}


def test_skill_toolset_exposes_progressive_disclosure_tools() -> None:
    toolset = build_skill_toolset()
    tools = asyncio.run(toolset.get_tools())
    tool_names = {t.name for t in tools}
    assert "list_skills" in tool_names
    assert "load_skill" in tool_names