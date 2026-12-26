"""Every rule fires on its own bad code, stays quiet on code that looks alike, and backs up what it says."""

import json
from pathlib import Path

import pytest

from parts import parts
from whorl_core.export.graph import build_graph
from whorl_core.export.make import make_map
from whorl_core.layout.function import draw_function
from whorl_core.layout.loop import draw_loop
from whorl_core.mapfile.check import check_findings, check_graph
from whorl_core.rules.boxes import call_box, function_picture
from whorl_core.rules.registry import RULES
from whorl_core.rules.rule import Hit
from whorl_core.rules.run import check
from whorl_core.rules.settings import read_settings
from whorl_core.store.update import update

ENGINE = Path(__file__).resolve().parents[2]
"""The engine's folder."""

FIXTURES = ENGINE / "rules" / "fixtures"


@pytest.fixture
def found(git, write):
    """
    Check some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives the store and what `check` finds.
    """

    def run(files):
        """
        Write the files and check them with every rule on, also those that come switched off.

        Parameters
        ----------
        files : dict of str to str
            What each holds, by path.

        Returns
        -------
        tuple of (sqlite3.Connection, dict)
            The store and the findings.
        """
        write({".whorl/config.toml": "[rules]\n" + "".join(f'{rule.id} = "on"\n' for rule in RULES), **files})
        db = update(git.root, print).db
        return db, check(db, read_settings(git.root))

    return run


def test_every_rule_has_fixtures():
    assert sorted(folder.name for folder in FIXTURES.iterdir()) == [rule.id for rule in RULES]


@pytest.mark.parametrize("rule", [rule.id for rule in RULES])
def test_a_rule_fires_where_it_should_and_nowhere_else(found, rule):
    fire, nofire = (parts(name, (FIXTURES / rule / name).read_text()) for name in ("fire.ts", "nofire.ts"))
    _, result = found({**fire, **nofire})
    lines = [(f"{path}:{number}", line) for path in sorted(fire) for number, line in enumerate(fire[path].splitlines(), 1)]
    marked = [place for place, line in lines if line.endswith(f"// {rule}")]
    assert marked
    assert [finding["at"] for finding in result["findings"] if finding["rule"] == rule] == marked


def test_every_rule_with_a_look_at_python_has_python_fixtures():
    for name in ("fire.py", "nofire.py"):
        assert sorted(file.parent.name for file in FIXTURES.glob(f"*/{name}")) == [rule.id for rule in RULES if rule.look_python]


@pytest.mark.parametrize("rule", [rule.id for rule in RULES if rule.look_python])
def test_a_rule_fires_in_python_where_it_should_and_nowhere_else(found, rule):
    fire, nofire = ((FIXTURES / rule / name).read_text() for name in ("fire.py", "nofire.py"))
    _, result = found({"fire.py": fire, "nofire.py": nofire})
    marked = [f"fire.py:{number}" for number, line in enumerate(fire.splitlines(), 1) if line.endswith(f"# {rule}")]
    assert [finding["at"] for finding in result["findings"] if finding["rule"] == rule] == marked


@pytest.mark.parametrize("rule", [rule.id for rule in RULES])
def test_a_finding_rests_on_boxes_and_lines_that_exist(git, found, rule):
    jsonschema = pytest.importorskip("jsonschema")
    db, result = found(parts("fire.ts", (FIXTURES / rule / "fire.ts").read_text()))
    jsonschema.validate(result, json.loads((ENGINE / "schema" / "findings.schema.json").read_text()))
    assert len({finding["id"] for finding in result["findings"]}) == len(result["findings"])
    for finding in result["findings"]:
        assert any(mark["kind"] == "cause" for mark in finding["marks"])
        kinds = [stop["graph"].partition("-")[0] for stop in finding["stack"]]
        if kinds in (["imports"], ["apps"], ["platform", "fn"], ["fn", "fn"]):
            boxes = {box["id"] for box in build_graph(db, git.root)["nodes"]}
            assert (
                {node for stop in finding["stack"] for node in stop["nodes"]} == {step["node"] for step in finding["path"]} <= boxes
            )
            continue
        assert kinds in (["fn", "lp"], ["fn"])
        for stop in finding["stack"]:
            draw = draw_function if stop["graph"].startswith("fn-") else draw_loop
            boxes = {box["id"] for box in draw(db, stop["graph"][3:])["nodes"]}
            assert set(stop["nodes"]) <= boxes
        assert {step["node"] for step in finding["path"]} <= boxes


@pytest.mark.parametrize("rule", [rule.id for rule in RULES])
def test_the_page_can_open_what_a_rule_finds(git, found, rule):
    """`whorl open` turns down a map with a problem, so one bad mark would hide the whole app."""
    found(parts("fire.ts", (FIXTURES / rule / "fire.ts").read_text()))
    graph, findings = make_map(git.root, print)
    assert rule in {finding["rule"] for finding in findings["findings"]}
    assert (check_graph(graph), check_findings(findings, graph)) == ([], [])


def test_an_id_stays_when_code_moves_and_changes_with_the_loop(found):
    loop = "export function f() { while (true) { step() } }"
    ids = [
        found({"a.ts": code})[1]["findings"][0]["id"]
        for code in (
            loop,
            f"// moved\n\n{loop}\nexport function g() {{}}",
            loop.replace("step()", "leap()"),
        )
    ]
    assert ids[0] == ids[1] != ids[2]


def test_a_finding_in_a_test_is_less_serious(found):
    loop = "export function f() { while (true) { step() } }"
    _, result = found({"src/a.ts": loop, "src/a.test.ts": loop, "src/contest/a.ts": loop})
    assert {finding["at"]: finding["severity"] for finding in result["findings"]} == {
        "src/a.ts:1": "high",
        "src/a.test.ts:1": "med",
        "src/contest/a.ts:1": "high",
    }


def test_a_dismissed_finding_still_fits_the_format(found):
    jsonschema = pytest.importorskip("jsonschema")
    _, result = found({"a.ts": 'export function f() {\n  while (true) step() // whorl-ignore WH001: reason="a worker"\n}'})
    [finding] = result["findings"]
    assert (finding["status"], finding["dismiss"]["note"]) == ("dismissed", "a worker")
    jsonschema.validate(result, json.loads((ENGINE / "schema" / "findings.schema.json").read_text()))


def test_an_id_of_a_small_part_of_a_function_follows_only_that_part(found, monkeypatch):
    """Two hits on the same code in one function still get ids of their own."""

    def hits(db):
        """
        Hit every call to ``bad``.

        Parameters
        ----------
        db : sqlite3.Connection
            The store.

        Yields
        ------
        whorl_core.rules.rule.Hit
            One for each.
        """
        for node, line in db.execute("SELECT caller, line FROM calls WHERE name = 'bad' ORDER BY number").fetchall():
            picture = function_picture(db, node)
            yield Hit(picture, [(call_box(picture, line)["id"], "bad")], ["bad"], [{"line": line, "kind": "cause"}], code="bad")

    monkeypatch.setattr("whorl_core.rules.run.RULES", [RULES[0]._replace(hits=hits)])
    before, after = (
        [finding["id"] for finding in found({"a.ts": f"export function f() {{\n {code} \n}}"})[1]["findings"]]
        for code in ("bad(1)\nbad(2)", "good()\nbad(1)\nbad(2)")
    )
    assert before == after
    assert len(set(before)) == 2
