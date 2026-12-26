"""What the pr-diagram skill is told on each branch that its evals use, without a model."""

import subprocess
from pathlib import Path

import pytest

from whorl_core.draw.ask import Wanted, answer

BRANCH = Path(__file__).resolve().parents[3] / "evals" / "_fixture" / "branch.sh"


@pytest.mark.parametrize(
    ("change", "first", "says"),
    [
        ("retry", "Worth a picture", "src/pay.ts:5"),
        ("path", "Worth a picture", "POST /orders"),
        ("rename", "Nothing looks different", ""),
    ],
)
def test_only_a_change_that_is_hard_to_follow_is_listed(tmp_path, change, first, says):
    subprocess.run(["bash", str(BRANCH), change], cwd=tmp_path, check=True, capture_output=True)
    lines = answer(tmp_path, "main", Wanted()).splitlines()
    assert lines[0].startswith(first)
    assert says in lines[-1 if len(lines) == 1 else 1]
