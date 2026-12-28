from pathlib import Path

from google.adk.skills import Skill, load_skills_from_dir
from google.adk.tools.skill_toolset import SkillDiscoveryMode, SkillToolset

DEFAULT_SKILLS_DIR = Path(__file__).parent / "skills"


def load_council_skills(skills_dir: Path | None = None) -> list[Skill]:
    target = skills_dir or DEFAULT_SKILLS_DIR
    return load_skills_from_dir(target)


def build_skill_toolset(skills_dir: Path | None = None) -> SkillToolset:
    """Create a lazy-loading SkillToolset for progressive disclosure."""
    skills = load_council_skills(skills_dir)
    return SkillToolset(
        skills=skills,
        discovery_mode=SkillDiscoveryMode.LAZY,
    )