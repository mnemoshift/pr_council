from pr_council.review_gate import validate_draft_deterministically
from pr_council.review_models import PRReviewReport, ReviewFinding


def test_deterministic_validator_accepts_grounded_report() -> None:
    report = PRReviewReport(
        verdict="REQUEST_CHANGES",
        summary="Found one blocker.",
        pr_description="## Summary\nFixes auth.",
        findings=[
            ReviewFinding(
                severity="BLOCKER",
                file_path="app.py",
                title="Shell injection",
                recommendation="Use list args without shell=True.",
            )
        ],
    )
    assert validate_draft_deterministically(report, ["app.py"]) == []


def test_deterministic_validator_catches_hallucinated_file_and_blocker_mismatch() -> None:
    report = PRReviewReport(
        verdict="APPROVE",
        summary="Looks fine.",
        pr_description="## Summary\nChanges.",
        findings=[
            ReviewFinding(
                severity="BLOCKER",
                file_path="nonexistent.py",
                title="Ghost bug",
                recommendation="Fix it.",
            )
        ],
    )
    errors = validate_draft_deterministically(report, ["app.py"])
    assert len(errors) == 2
    assert any("nonexistent.py" in e for e in errors)
    assert any("BLOCKER" in e for e in errors)