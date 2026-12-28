import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )

@pytest.fixture
def git_cmd() -> Callable [..., None]:
    return _git

@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "demo-repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Dev")
    _git(repo, "config", "user.email", "dev@example.com")

    (repo / "app.py").write_text("def greet(name: str) -> str:\n    return f'Hi {name}'\n")
    # Intentional unused import in untouched legacy file to verify scoping
    (repo / "legacy.py").write_text("import os\n\nVALUE = 1\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: initial commit")
    return repo
