from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["BLOCKER", "WARNING", "NIT"]
ReviewVerdict = Literal["APPROVE", "REQUEST_CHANGES", "COMMENT"]
CriticDecision = Literal["APPROVE", "REVISE"]


class ReviewFinding(BaseModel):
    model_config = ConfigDict(frozen=True)

    severity: Severity
    file_path: str = Field(description="Exact relative path from changed_file_paths.")
    title: str
    recommendation: str


class PRReviewReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    verdict: ReviewVerdict
    summary: str = Field(description="Concise 2-4 sentence executive summary.")
    pr_description: str = Field(description="Ready-to-paste PR description in Markdown.")
    findings: list[ReviewFinding] = Field(default_factory=list)


class CriticVerdict(BaseModel):
    model_config = ConfigDict(frozen=True)

    decision: CriticDecision
    issues: list[str] = Field(default_factory=list)
    feedback: str = Field(default="", description="Actionable revision instructions if REVISE.")