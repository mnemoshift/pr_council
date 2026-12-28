import json
import re
import shutil
import subprocess
from pathlib import Path

from pr_council.mcp_server.models import (
    ChangedFile,
    CommitInfo,
    DiffResult,
    InspectMode,
    LintIssue,
    LintResult,
    RepoContext,
)

_REF_RANGE_RE = re.compile(r"^[A-Za-z0-9._/^~@{}-]+$")
_GIT_TIMEOUT_S = 15
_RUFF_TIMEOUT_S = 30


class GitInspectorError(Exception):
    """Base error for git-inspector operations."""


class InvalidInputError(GitInspectorError):
    """Raised when caller supplies an unsafe or malformed argument."""


class GitCommandError(GitInspectorError):
    """Raised when a git or linter subprocess fails."""


def _validate_ref_range(ref_range: str | None) -> str | None:
    if ref_range is None:
        return None
    cleaned = ref_range.strip()
    if not cleaned:
        raise InvalidInputError("ref_range cannot be empty whitespace.")
    if cleaned.startswith("-") or not _REF_RANGE_RE.match(cleaned):
        raise InvalidInputError(f"Unsafe or invalid ref_range: {ref_range!r}")
    return cleaned


def _validate_file_path(repo_root: Path, file_path: str | None) -> str | None:
    if file_path is None:
        return None
    cleaned = file_path.strip()
    if not cleaned or cleaned.startswith("-"):
        raise InvalidInputError(f"Unsafe or invalid file_path: {file_path!r}")
    candidate = Path(cleaned)
    if candidate.is_absolute():
        raise InvalidInputError("file_path must be relative to the repository root.")
    resolved = (repo_root / candidate).resolve()
    if not resolved.is_relative_to(repo_root):
        raise InvalidInputError("file_path escapes the repository root.")
    return cleaned


def _run_git(repo_root: Path, args: list[str]) -> str:
    if shutil.which("git") is None:
        raise GitCommandError("git executable not found in PATH.")
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired as err:
        raise GitCommandError(f"git command timed out: git {' '.join(args)}") from err

    if proc.returncode != 0:
        stderr = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise GitCommandError(f"git {' '.join(args)} failed: {stderr}")
    return proc.stdout


def resolve_repo_root(repo_path: str | Path) -> Path:
    path = Path(repo_path).expanduser().resolve()
    if not path.is_dir():
        raise InvalidInputError(f"Repository path does not exist: {path}")
    top_level = _run_git(path, ["rev-parse", "--show-toplevel"]).strip()
    return Path(top_level).resolve()


def _diff_target_args(ref_range: str | None) -> tuple[InspectMode, list[str]]:
    if ref_range is None:
        return "working_tree", ["HEAD"]
    return "ref_range", [ref_range]


def get_repo_context(repo_path: str | Path, ref_range: str | None = None) -> RepoContext:
    repo_root = resolve_repo_root(repo_path)
    safe_ref = _validate_ref_range(ref_range)
    mode, target = _diff_target_args(safe_ref)

    branch = _run_git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]).strip()
    head_sha = _run_git(repo_root, ["rev-parse", "--short", "HEAD"]).strip()

    status_out = _run_git(repo_root, ["diff", *target, "--name-status"])
    numstat_out = _run_git(repo_root, ["diff", *target, "--numstat"])

    status_by_path: dict[str, str] = {}
    for line in status_out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        code = parts[0][0]
        file_key = parts[-1]
        status_by_path[file_key] = code

    changed_files: list[ChangedFile] = []
    for line in numstat_out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        added_raw, deleted_raw = parts[0], parts[1]
        file_key = parts[-1]
        added = int(added_raw) if added_raw.isdigit() else 0
        deleted = int(deleted_raw) if deleted_raw.isdigit() else 0
        changed_files.append(
            ChangedFile(
                path=file_key,
                status=status_by_path.get(file_key, "M"),
                added=added,
                deleted=deleted,
            )
        )

    return RepoContext(
        repo_path=str(repo_root),
        branch=branch,
        head_sha=head_sha,
        mode=mode,
        ref_range=safe_ref,
        changed_files=changed_files,
    )


def get_diff(
    repo_path: str | Path,
    ref_range: str | None = None,
    file_path: str | None = None,
    max_chars: int = 24_000,
) -> DiffResult:
    if max_chars <= 0:
        raise InvalidInputError("max_chars must be a positive integer.")

    repo_root = resolve_repo_root(repo_path)
    safe_ref = _validate_ref_range(ref_range)
    safe_file = _validate_file_path(repo_root, file_path)
    mode, target = _diff_target_args(safe_ref)

    args = ["diff", *target]
    if safe_file is not None:
        args.extend(["--", safe_file])

    raw_diff = _run_git(repo_root, args)
    total_chars = len(raw_diff)
    truncated = total_chars > max_chars
    clipped = raw_diff[:max_chars] if truncated else raw_diff

    return DiffResult(
        mode=mode,
        ref_range=safe_ref,
        file_path=safe_file,
        diff=clipped,
        truncated=truncated,
        total_chars=total_chars,
    )


def get_recent_commits(
    repo_path: str | Path,
    ref_range: str | None = None,
    limit: int = 10,
) -> list[CommitInfo]:
    if limit <= 0 or limit > 100:
        raise InvalidInputError("limit must be between 1 and 100.")

    repo_root = resolve_repo_root(repo_path)
    safe_ref = _validate_ref_range(ref_range)

    args = ["log"]
    if safe_ref is not None:
        args.append(safe_ref)
    args.extend(["-n", str(limit), "--format=%h%x1f%s%x1f%an"])

    raw = _run_git(repo_root, args)
    commits: list[CommitInfo] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        sha, subject, author = line.split("\x1f", maxsplit=2)
        commits.append(CommitInfo(sha=sha, subject=subject, author=author))
    return commits


def run_lint_check(repo_path: str | Path, ref_range: str | None = None) -> LintResult:
    context = get_repo_context(repo_path, ref_range=ref_range)
    repo_root = Path(context.repo_path)

    py_files = [
        f.path
        for f in context.changed_files
        if f.path.endswith(".py") and f.status != "D" and (repo_root / f.path).is_file()
    ]
    if not py_files:
        return LintResult(
            available=True,
            checked_files=[],
            issues=[],
            note="No modified Python files to lint.",
        )

    ruff_bin = shutil.which("ruff")
    if ruff_bin is None:
        return LintResult(
            available=False,
            checked_files=[],
            issues=[],
            note="ruff executable not found in PATH.",
        )

    try:
        proc = subprocess.run(
            [ruff_bin, "check", "--output-format", "json", "--", *py_files],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=_RUFF_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired as err:
        raise GitCommandError("ruff check timed out.") from err

    if proc.returncode not in (0, 1):
        stderr = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise GitCommandError(f"ruff check failed: {stderr}")

    raw_items = json.loads(proc.stdout) if proc.stdout.strip() else []
    issues = [
        LintIssue(
            file=str(Path(item["filename"]).relative_to(repo_root))
            if Path(item["filename"]).is_absolute()
            and Path(item["filename"]).is_relative_to(repo_root)
            else item["filename"],
            line=item["location"]["row"],
            column=item["location"]["column"],
            code=item.get("code") or "UNKNOWN",
            message=item["message"],
        )
        for item in raw_items
    ]
    return LintResult(available=True, checked_files=py_files, issues=issues)