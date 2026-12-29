from typing import Any

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import FunctionNode

from pr_council.review_models import CriticVerdict, PRReviewReport


def validate_draft_deterministically(
    draft: PRReviewReport,
    changed_file_paths: list[str],
) -> list[str]:
    """Check hard invariants that must never rely solely on an LLM critic."""
    errors: list[str] = []
    allowed = set(changed_file_paths)

    for finding in draft.findings:
        if finding.file_path not in allowed:
            errors.append(
                f"Hallucinated file_path {finding.file_path!r} is not in changed_file_paths."
            )

    has_blocker = any(f.severity == "BLOCKER" for f in draft.findings)
    if has_blocker and draft.verdict == "APPROVE":
        errors.append("Inconsistent verdict: cannot APPROVE when BLOCKER findings exist.")

    return errors


def _parse_model[T: (PRReviewReport, CriticVerdict)](raw: Any, cls: type[T]) -> T | None:
    if isinstance(raw, cls):
        return raw
    if isinstance(raw, dict):
        return cls.model_validate(raw)
    if isinstance(raw, str) and raw.strip():
        return cls.model_validate_json(raw)
    return None


def make_review_gate_node(*, max_iterations: int = 2) -> FunctionNode:
    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1.")

    def review_gate(ctx: Context) -> Event:
        iteration = int(ctx.state.get("review_iterations", 0)) + 1
        ctx.state["review_iterations"] = iteration

        changed_paths: list[str] = list(ctx.state.get("changed_file_paths", []))
        draft = _parse_model(ctx.state.get("draft_report"), PRReviewReport)
        critic = _parse_model(ctx.state.get("critic_verdict"), CriticVerdict)

        hard_errors = (
            validate_draft_deterministically(draft, changed_paths)
            if draft is not None
            else ["draft_report is missing or invalid JSON."]
        )
        critic_wants_revise = critic is not None and critic.decision == "REVISE"

        if not hard_errors and not critic_wants_revise:
            ctx.state["critic_approved"] = True
            ctx.state["critic_feedback"] = ""
            return Event(
                route="done",
                output={"iteration": iteration, "approved": True, "action": "done"},
            )

        feedback_parts: list[str] = []
        if hard_errors:
            feedback_parts.append("Deterministic checks failed:\n- " + "\n- ".join(hard_errors))
        if critic_wants_revise and critic is not None:
            if critic.issues:
                feedback_parts.append("Critic issues:\n- " + "\n- ".join(critic.issues))
            if critic.feedback:
                feedback_parts.append(f"Critic feedback: {critic.feedback}")

        combined_feedback = "\n\n".join(feedback_parts)
        ctx.state["critic_feedback"] = combined_feedback

        if iteration < max_iterations:
            ctx.state["critic_approved"] = False
            return Event(
                route="revise",
                output={"iteration": iteration, "approved": False, "action": "revise"},
            )

        ctx.state["critic_approved"] = False
        return Event(
            route="done",
            output={"iteration": iteration, "approved": False, "action": "max_iterations_reached"},
        )

    return FunctionNode(func=review_gate, name="review_gate")