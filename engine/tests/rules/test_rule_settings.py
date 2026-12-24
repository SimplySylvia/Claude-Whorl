"""What a team can say about each rule."""

import pytest

from whorl_core.rules.registry import RULES
from whorl_core.rules.run import check
from whorl_core.rules.settings import BadSettings, Choice, choices
from whorl_core.store.update import update

LOOP = "export function f() { while (true) { step() } }"
"""Code that WH001 fires on."""


def test_saying_nothing_leaves_every_rule_as_it_comes():
    assert choices({}) == {rule.id: Choice(rule.on, rule.base) for rule in RULES}


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("off", Choice(False, "high")),
        ("on", Choice(True, "high")),
        ("low", Choice(True, "low")),
        ({"severity": "med", "skip": ["a/"]}, Choice(True, "med", ("b", "a/"))),
        ({"skip": []}, Choice(True, "high")),
    ],
)
def test_a_rule_can_be_set(said, expected):
    everywhere = {"skip": ["b"]} if expected.skip else {}
    assert choices({**everywhere, "rules": {"WH001": said}})["WH001"] == expected


@pytest.mark.parametrize(
    "said",
    [
        {"rule": {}},
        {"rules": "off"},
        {"rules": {"WH999": "off"}},
        {"rules": {"WH001": "of"}},
        {"rules": {"WH001": False}},
        {"rules": {"WH001": {"level": "low"}}},
        {"rules": {"WH001": {"severity": ["low"]}}},
        {"skip": "src/"},
        {"skip": [""]},
    ],
)
def test_a_mistake_is_never_passed_over(said):
    with pytest.raises(BadSettings, match="config.toml"):
        choices(said)


@pytest.mark.parametrize(
    ("skipped", "file", "covered"),
    [
        ("src/old/", "src/old/a/b.ts", False),
        ("src/old", "src/old/a.ts", False),
        ("src/old", "src/older.ts", True),
        ("src/a.ts", "src/a.ts", False),
        ("old/", "src/old/a.ts", True),
        ("**/old/", "src/old/a.ts", False),
        ("**/*.test.ts", "a.test.ts", False),
        ("src/*.ts", "src/a.ts", False),
        ("src/*.ts", "src/b/a.ts", True),
        ("app/[id]/", "app/[id]/page.ts", False),
    ],
)
def test_which_files_a_rule_leaves_alone(skipped, file, covered):
    assert Choice(True, "low", (skipped,)).covers(file) is covered


def test_a_level_is_still_weighed_and_a_skipped_file_is_not_told(git, write):
    write({"a.ts": LOOP, "a.test.ts": LOOP, "old/a.ts": LOOP})
    wanted = choices({"rules": {"WH001": {"severity": "med", "skip": ["old/"]}}})
    found = check(update(git.root, print).db, wanted)["findings"]
    assert {finding["at"]: finding["severity"] for finding in found} == {"a.ts:1": "med", "a.test.ts:1": "low"}
