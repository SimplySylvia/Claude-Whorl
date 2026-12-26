"""Every finding about the platform names a place in the code and one in the files that deploy it."""

import json
import re
from pathlib import Path

import pytest

from parts import parts
from whorl_core.__main__ import main

FIXTURES = Path(__file__).resolve().parents[2] / "rules" / "fixtures"
"""The examples of every rule."""

PLATFORM = ("WH042", "WH043", "WH044", "WH045")
"""The rules that hold the code against what it runs on."""


@pytest.mark.parametrize("rule", PLATFORM)
def test_a_finding_has_a_line_on_both_sides(git, write, rule):
    write(parts("fire.ts", (FIXTURES / rule / "fire.ts").read_text()))
    assert main(["export", str(git.root)]) == 0
    told = json.loads((git.root / ".whorl" / "findings.json").read_text(encoding="utf-8"))
    found = [finding for finding in told["findings"] if finding["rule"] == rule]
    assert found
    for finding in found:
        files = re.findall(r"\(([^():]+):\d+\)", " ".join(step["text"] for step in finding["path"]))
        assert {Path(file).suffix for file in files} == {".ts", ".tf"}
        assert " by default" not in str(finding["path"]) or any("https://" in why for why in finding["why"])
