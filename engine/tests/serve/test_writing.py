"""What Claude writes is kept only when the map and the code bear it out, and it never changes a fact."""

import json
import re

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load
from whorl_core.store import update as updating


@pytest.fixture
def finding(ask):
    """
    Find the one finding of the repo.

    Parameters
    ----------
    ask : collections.abc.Callable
        Asks a tool.

    Returns
    -------
    tuple of (str, list of str)
        Its id, and the boxes that can be cited for it.
    """
    [name] = re.findall(r"wh-\w+", ask("findings", rule="WH015")[1])
    return name, re.findall(r"\[(lp-[^\]]+)\]", ask("findings", id=name)[1])


def exported(root):
    """
    Export the map and read it back.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    tuple of (dict, dict)
        What graph.json and findings.json hold, which pass every check.
    """
    assert main(["export", str(root)]) == 0
    graph, findings, checked = load(root / ".whorl")
    assert [problems for _, problems in checked] == [[], []]
    return graph, findings


def test_an_explanation_is_kept_and_shown_beside_the_finding(ask, git, finding):
    name, boxes = finding
    words = {"explanation": "Each order waits for `prisma.order.findUnique`.", "cites": boxes[:1], "agent": "auditor"}
    failed, said = ask("post_triage", finding=name, **words)
    assert not failed and "It stays open" in said
    assert "Explained by auditor: Each order waits" in ask("findings", id=name)[1]
    assert name in ask("findings", explained=True)[1] and name not in ask("findings", explained=False)[1]
    [one] = [one for one in exported(git.root)[1]["findings"] if one["id"] == name]
    assert one["status"] == "open"
    assert {key: one["triage"][key] for key in words} == words


def test_a_second_explanation_takes_the_place_of_the_first(ask, finding):
    name, boxes = finding
    ask("post_triage", finding=name, explanation="First.", cites=boxes, fp_reason="Only three orders.")
    assert "Likely a false positive: Only three orders." in ask("findings", id=name)[1]
    ask("post_triage", finding=name, explanation="Second.", cites=boxes)
    said = ask("findings", id=name)[1]
    assert "Second." in said and "First." not in said and "Likely" not in said


def test_what_the_map_does_not_bear_out_is_refused(ask, finding):
    name, boxes = finding
    fine = {"finding": name, "explanation": "It waits.", "cites": boxes[:1]}
    bad = [
        {"finding": "wh-000000000000"},
        {"cites": []},
        {"cites": ["lp-0000000000000000#head"]},
        {"cites": [boxes[0].partition("#")[0] + "#nothing"]},
        {"cites": [*boxes, "fn-0#fn"]},
        {"explanation": ""},
        {"explanation": "It waits for `prisma.order.findMany`."},
        {"fp_reason": "See `LIMIT 1`."},
        {"status": "dismissed"},
    ]
    for change in bad:
        assert ask("post_triage", **{**fine, **change})[0], change
    assert "Explained by" not in ask("findings", id=name)[1]
    assert not ask("post_triage", **fine)[0]


def test_one_of_the_boxes_must_be_the_findings_own(ask, finding):
    [send] = re.findall(r"fn-\w+", ask("callers", file="src/mail.ts", symbol="send")[1].splitlines()[0])
    failed, said = ask("post_triage", finding=finding[0], explanation="It sends.", cites=[f"{send}#fn"])
    assert failed and "Cite at least one box of this finding" in said


def test_a_function_that_another_tool_named_can_be_cited(ask, git, finding):
    name, boxes = finding
    [send] = re.findall(r"fn-\w+", ask("callers", file="src/mail.ts", symbol="send")[1].splitlines()[0])
    words = {"finding": name, "explanation": "`send` does `return post(order)` for each."}
    failed, said = ask("post_triage", cites=boxes[:1], **words)
    assert failed and "also cite the function there" in said
    assert not ask("post_triage", cites=[boxes[0], send], **words)[0]
    [one] = [one for one in exported(git.root)[1]["findings"] if one["id"] == name]
    assert one["triage"]["cites"] == [boxes[0], f"{send}#fn"]


def test_a_function_drawn_inside_another_stands_for_that_one(ask, git, finding):
    name, boxes = finding
    said = ask("query", sql="SELECT i.id, o.id FROM nodes i JOIN nodes o ON o.id = i.around WHERE i.name = 'start/<map>'")[1]
    inner, outer = said.splitlines()[1].split("\t")
    assert not ask("post_triage", finding=name, explanation="It waits.", cites=[*boxes, f"fn-{inner}"])[0]
    [one] = [one for one in exported(git.root)[1]["findings"] if one["id"] == name]
    assert f"fn-{outer}#fn" in one["triage"]["cites"]


def test_an_explanation_goes_when_the_code_it_is_about_changes(ask, git, write, finding):
    name, boxes = finding
    ask("post_triage", finding=name, explanation="It waits.", cites=boxes)
    code = (git.root / "src" / "orders.ts").read_text()
    write({"src/orders.ts": "// moved\n" + code})
    assert "Explained by claude" in ask("findings", id=name)[1]
    write({"src/orders.ts": code.replace("await send(order)", "await send(order, 1)")})
    assert not [one for one in exported(git.root)[1]["findings"] if "triage" in one]


def test_a_name_is_told_with_the_function_and_put_on_its_box(ask, git):
    [tell] = re.findall(r"fn-\w+", ask("callers", file="src/orders.ts", symbol="tell")[1].splitlines()[0])
    assert not ask("post_label", node=tell, label="Mail every order", summary="Looks up each order and mails it.")[0]
    assert "Claude calls it: Mail every order. Looks up" in ask("whorl_context", file="src/orders.ts", symbol="tell")[1]
    [box] = [box for box in exported(git.root)[0]["nodes"] if box["id"] == f"{tell}#fn"]
    assert (box["label"], box["llm_label"]) == ("tell()", "Mail every order")
    assert ask("post_label", node=tell, label="x" * 41)[0]
    assert ask("post_label", node="f-src", label="Source")[0]


def test_what_was_said_outlives_a_store_of_another_version(ask, finding, monkeypatch):
    name, boxes = finding
    ask("post_triage", finding=name, explanation="It waits.", cites=boxes)
    before = ask("query", sql="SELECT * FROM triage")
    monkeypatch.setattr(updating, "MADE_BY", "other")
    assert ask("query", sql="SELECT * FROM triage") == before
    assert json.loads(before[1].splitlines()[1].split("\t")[-1]) == boxes
