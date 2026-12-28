from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

InspectMode = Literal["working_tree", "ref_range"]


class ChangedFile(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str
    status: str = Field(description="Git status code, e.g. A, M, D, R")
    added: int = Field(ge=0)
    deleted: int = Field(ge=0)


class RepoContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    repo_path: str
    branch: str
    head_sha: str
    mode: InspectMode
    ref_range: str | None = None
    changed_files: list[ChangedFile] = Field(default_factory=list)


class DiffResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    mode: InspectMode
    ref_range: str | None = None
    file_path: str | None = None
    diff: str
    truncated: bool = False
    total_chars: int = Field(ge=0)


class CommitInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    sha: str
    subject: str
    author: str


class LintIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    file: str
    line: int = Field(ge=1)
    column: int = Field(ge=1)
    code: str
    message: str


class LintResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    available: bool
    checked_files: list[str] = Field(default_factory=list)
    issues: list[LintIssue] = Field(default_factory=list)
    note: str | None = None