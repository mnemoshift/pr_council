from pr_council.agents.review_loop import build_evidence_critic, build_pr_synthesizer
from pr_council.review_models import CriticVerdict, PRReviewReport


def test_review_loop_agents_contracts() -> None:
    synthesizer = build_pr_synthesizer(model="gemini-4-hydrogen")
    critic = build_evidence_critic(model="gemini-4-hydrogen")

    assert synthesizer.name == "pr_synthesizer"
    assert synthesizer.output_schema is PRReviewReport
    assert synthesizer.output_key == "draft_report"
    assert synthesizer.tools == []

    assert critic.name == "evidence_critic"
    assert critic.output_schema is CriticVerdict
    assert critic.output_key == "critic_verdict"
    assert critic.tools == []