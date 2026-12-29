import os
from pathlib import Path

from pr_council.workflow import build_pr_council_workflow

_repo_path = Path(os.environ.get("PR_COUNCIL_REPO_PATH", ".")).expanduser().resolve()
_ref_range = os.environ.get("PR_COUNCIL_REF_RANGE") or None

root_agent = build_pr_council_workflow(
    _repo_path,
    ref_range=_ref_range,
)