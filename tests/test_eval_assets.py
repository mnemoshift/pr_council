from pathlib import Path

from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_set import EvalSet

_EVALS_DIR = Path(__file__).resolve().parent.parent / "evals"


def test_eval_config_and_evalset_are_valid_adk_schemas() -> None:
    cfg = EvalConfig.model_validate_json((_EVALS_DIR / "eval_config.json").read_text())
    assert "tool_trajectory_avg_score" in cfg.criteria

    eval_set = EvalSet.model_validate_json((_EVALS_DIR / "pr_council.evalset.json").read_text())
    assert eval_set.eval_set_id == "pr_council_evals"
    assert len(eval_set.eval_cases) == 1