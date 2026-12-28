from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from pr_council.config import build_model
from pr_council.mcp_client import DOCS_REVIEW_TOOLS, build_git_mcp_toolset

_DOCS_INSTRUCTION = """You are a concise technical documentation reviewer.
The triage step detected a documentation-only change touching these files:
{changed_file_paths}

Instructions:
1. Call the MCP tool `get_diff` (pass `ref_range` if provided in state: {ref_range?}) to inspect 
   the exact diff.
2. Review ONLY what actually changed in the diff — never invent files or lines.
3. Produce a short, structured Markdown review with:
   - **Summary** (1-2 sentences)
   - **Suggestions** (clarity, broken links, misleading statements, or "None — looks good.")
   - **Verdict**: APPROVE or REQUEST_CHANGES
"""


def build_docs_reviewer(
    repo_path: str | Path,
    *,
    model: LiteLlm | str | None = None,
) -> LlmAgent:
    return LlmAgent(
        name="fast_docs_reviewer",
        model=model or build_model(),
        description="Fast reviewer for documentation-only changes.",
        instruction=_DOCS_INSTRUCTION,
        tools=[build_git_mcp_toolset(repo_path, tool_filter=DOCS_REVIEW_TOOLS)],
        output_key="final_report",
    )