"""The page that lists what Whorl looks for names every rule, and each example on it is one the rule fires on."""

import re
from pathlib import Path

import pytest

from parts import parts
from whorl_core.rules.registry import RULES
from whorl_core.rules.run import check
from whorl_core.rules.settings import read_settings
from whorl_core.store.update import update

PAGE = (Path(__file__).resolve().parents[3] / "docs" / "what-whorl-looks-for.md").read_text("utf8")
"""The page."""

LEVELS = {"info": "Info", "low": "Low", "med": "Medium", "high": "High"}
"""What the page calls each level."""

SECTION = re.compile(r"^### (WH\w+): (.+?)\n(.*?)(?=^#|\Z)", re.M | re.S)
"""One rule's part of the page: its id, its title and the rest."""


def test_the_page_has_every_rule_and_no_other():
    assert sorted((id, title) for id, title, _ in SECTION.findall(PAGE)) == sorted((rule.id, rule.title) for rule in RULES)


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.id)
def test_the_table_has_each_rule_as_it_is(rule):
    level = LEVELS[rule.base] + ("" if rule.on else ", off by default")
    assert f"| [{rule.id}](#{rule.id.lower()}) | {rule.title} | {level} |" in PAGE
    assert f'<a id="{rule.id.lower()}"></a>' in PAGE


def test_each_example_fires_its_rule(git, write):
    examples = {id: re.search(r"```ts\n(.*?)```", text, re.S)[1] for id, _, text in SECTION.findall(PAGE)}
    write({
        ".whorl/config.toml": "[rules]\n" + "".join(f'{rule.id} = "on"\n' for rule in RULES),
        **{path: code for id, example in examples.items() for path, code in parts(f"src/{id}.ts", example).items()},
    })
    findings = check(update(git.root, print).db, read_settings(git.root))["findings"]
    fired = {(finding["at"].split("/")[1][:len(finding["rule"])], finding["rule"]) for finding in findings}
    assert {(id, id) for id in examples} <= fired
