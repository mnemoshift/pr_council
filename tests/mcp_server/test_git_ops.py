from collections.abc import Callable
from pathlib import Path

import pytest

from pr_council.mcp_server.git_ops import (
    InvalidInputError,
    get_diff,
    get_recent_commits,
    get_repo_context,
    run_lint_check,
)


def test_working_tree_context_and_diff(sample_repo: Path, git_cmd: Callable[..., None]) -> None:
    (sample_repo / "app.py").write_text(
        "def greet(name: str) -> str:\n    return f'Hello, {name}!'\n"
    )
    (sample_repo / "README.md").write_text("# Demo\n")
    git_cmd(sample_repo, "add", "README.md")

    ctx = get_repo_context(sample_repo)
    assert ctx.mode == "working_tree"
    assert ctx.branch == "main"
    by_path = {f.path: f for f in ctx.changed_files}
    assert set(by_path) == {"app.py", "README.md"}
    assert by_path["app.py"].status == "M"
    assert by_path["README.md"].status == "A"

    full_diff = get_diff(sample_repo)
    assert "README.md" in full_diff.diff
    assert "Hello, {name}!" in full_diff.diff
    assert full_diff.truncated is False

    single_diff = get_diff(sample_repo, file_path="app.py")
    assert "Hello, {name}!" in single_diff.diff
    assert "README.md" not in single_diff.diff


def test_ref_range_pr_mode_and_commits(sample_repo: Path, git_cmd: Callable[..., None]) -> None:
    git_cmd(sample_repo, "checkout", "-b", "feat/greeting")
    (sample_repo / "app.py").write_text(
        "def greet(name: str) -> str:\n    return f'Welcome, {name}!'\n"
    )
    git_cmd(sample_repo, "add", "app.py")
    git_cmd(sample_repo, "commit", "-m", "feat: personalize greeting")

    ctx = get_repo_context(sample_repo, ref_range="main..HEAD")
    assert ctx.mode == "ref_range"
    assert ctx.ref_range == "main..HEAD"
    assert [f.path for f in ctx.changed_files] == ["app.py"]

    commits = get_recent_commits(sample_repo, ref_range="main..HEAD")
    assert len(commits) == 1
    assert commits[0].subject == "feat: personalize greeting"
    assert commits[0].author == "Test Dev"


def test_diff_truncation(sample_repo: Path) -> None:
    (sample_repo / "app.py").write_text("x = '" + ("a" * 200) + "'\n")
    result = get_diff(sample_repo, max_chars=40)
    assert result.truncated is True
    assert len(result.diff) == 40
    assert result.total_chars > 40


def test_run_lint_check_scopes_to_changed_python_files(sample_repo: Path) -> None:
    (sample_repo / "app.py").write_text("import sys\n\ndef greet() -> str:\n    return 'hi'\n")
    lint = run_lint_check(sample_repo)
    assert lint.available is True
    assert lint.checked_files == ["app.py"]
    assert any(issue.code == "F401" and issue.file == "app.py" for issue in lint.issues)
    assert all(issue.file != "legacy.py" for issue in lint.issues)


@pytest.mark.parametrize(
    "bad_ref",
    ["--output=/tmp/pwn", "main; rm -rf /", "   ", "HEAD && echo hi"],
)
def test_rejects_unsafe_ref_range(sample_repo: Path, bad_ref: str) -> None:
    with pytest.raises(InvalidInputError):
        get_repo_context(sample_repo, ref_range=bad_ref)


@pytest.mark.parametrize(
    "bad_path",
    ["../outside.py", "/etc/passwd", "--stat", "   "],
)
def test_rejects_unsafe_file_path(sample_repo: Path, bad_path: str) -> None:
    with pytest.raises(InvalidInputError):
        get_diff(sample_repo, file_path=bad_path)