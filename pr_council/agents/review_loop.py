from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from pr_council.config import build_model
from pr_council.review_models import CriticVerdict, PRReviewReport

_SYNTHESIZER_INSTRUCTION = """You are the Lead PR Review Synthesizer.
Synthesize the specialist reports below into one crisp, deduplicated PR review report.

Allowed file paths from git diff (ONLY cite paths from this exact list):
{changed_file_paths}

--- Security Review ---
{security_report}

--- Architecture Review ---
{architecture_report}

--- Test Impact Review ---
{test_report}

--- Previous Critic Feedback (if revising) ---
{critic_feedback?}

Rules:
1. Every `finding.file_path` MUST exactly match one path from `changed_file_paths`.
2. Deduplicate overlapping findings across reviewers and keep recommendations concrete.
3. If any finding has severity `BLOCKER`, `verdict` MUST be `REQUEST_CHANGES`.
4. Write a concise, ready-to-paste `pr_description` in Markdown summarizing the real changes.
5. If previous critic feedback is present, address every listed issue directly.
"""

_CRITIC_INSTRUCTION = """You are a strict but fair Evidence Critic reviewing a draft PR report.

Allowed file paths from git diff:
{changed_file_paths}

--- Draft PR Review Report ---
{draft_report}

--- Original Specialist Reports ---
Security: {security_report}
Architecture: {architecture_report}
Tests: {test_report}

Evaluate the draft on 4 criteria:
1. Grounding: all cited `file_path` values exist in `changed_file_paths` and match real claims.
2. Completeness: no genuine BLOCKER or major WARNING from the specialists was silently dropped.
3. Actionability: recommendations are specific and concrete (no vague fluff).
4. Consistency: verdict matches the severity of findings.

Return `decision="APPROVE"` if the draft is solid and accurate (do not nitpick minor phrasing).
Return `decision="REVISE"` only for concrete defects, with clear `issues` and `feedback`.
"""


def build_pr_synthesizer(*, model: LiteLlm | str | None = None) -> LlmAgent:
    return LlmAgent(
        name="pr_synthesizer",
        model=model or build_model(),
        description="Synthesizes specialist reviews into a structured PRReviewReport.",
        instruction=_SYNTHESIZER_INSTRUCTION,
        output_schema=PRReviewReport,
        output_key="draft_report",
    )


def build_evidence_critic(*, model: LiteLlm | str | None = None) -> LlmAgent:
    return LlmAgent(
        name="evidence_critic",
        model=model or build_model(),
        description="Audits draft PRReviewReport for grounding, completeness, and consistency.",
        instruction=_CRITIC_INSTRUCTION,
        output_schema=CriticVerdict,
        output_key="critic_verdict",
    )