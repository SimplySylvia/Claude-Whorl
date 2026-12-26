"""What Claude writes is kept only when the map and the code bear it out, and it never changes a fact."""

import contextlib
import json
import re
import sqlite3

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
    assert not ask("post_label", labels=[{"node": tell, "label": "Mail every order", "summary": "Looks up each order and mails it."}])[0]
    assert "Claude calls it: Mail every order. Looks up" in ask("whorl_context", file="src/orders.ts", symbol="tell")[1]
    [box] = [box for box in exported(git.root)[0]["nodes"] if box["id"] == f"{tell}#fn"]
    assert (box["label"], box["llm_label"]) == ("tell()", "Mail every order")


def test_the_good_names_are_kept_and_the_others_are_named(ask, git):
    [tell] = re.findall(r"fn-\w+", ask("callers", file="src/orders.ts", symbol="tell")[1].splitlines()[0])
    names = [{"node": tell, "label": "Tell"}, {"node": tell, "label": "x" * 41}, {"node": "f-src", "label": "Source"}]
    failed, said = ask("post_label", labels=names)
    assert not failed and "Kept 1 of 3" in said and "41 characters" in said and "f-src: No box" in said
    assert ask("post_label", labels=names[1:])[0]
    assert "has 41, and 40 is the most" in ask("post_label", labels=names[:1] * 41)[1]


def test_a_name_is_old_once_the_code_is_another_and_the_function_waits_for_a_new_one(ask, git, write):
    [tell] = re.findall(r"fn-\w+", ask("callers", file="src/orders.ts", symbol="tell")[1].splitlines()[0])
    waits = lambda: f"[{tell}#fn]" in ask("unnamed", kind="function", limit=40)[1]
    assert waits()
    ask("post_label", labels=[{"node": tell, "label": "Mail every order"}])
    assert not waits()
    code = (git.root / "src" / "orders.ts").read_text()
    write({"src/orders.ts": "// moved\n" + code})
    assert not waits() and not any("llm_old" in box for box in exported(git.root)[0]["nodes"])
    write({"src/orders.ts": code.replace("await send(order)", "await send(order, 1)")})
    assert waits() and "before its code changed: Mail" in ask("whorl_context", file="src/orders.ts", symbol="tell")[1]
    assert [box["id"] for box in exported(git.root)[0]["nodes"] if box.get("llm_old")] == [f"{tell}#fn"]


def test_a_loop_has_a_name_too(ask, git, finding):
    _, [loop, *_] = finding
    assert not ask("post_label", labels=[{"node": loop, "label": "Each order"}])[0]
    [box] = [box for box in exported(git.root)[0]["nodes"] if box["id"] == loop]
    assert box["llm_label"] == "Each order" and "llm_old" not in box


SHOP = {
    "package.json": '{"name": "shop", "scripts": {"start": "node ."}, "dependencies": {"express": "5"}}',
    "src/app.ts": """import express from "express";
import { charge } from "./pay";
const app = express();
app.post("/orders", async (req, res) => {
  if (!req.body) return res.status(400).send();
  res.json(await charge(req.body));
});
app.listen(3000);
""",
    "src/pay.ts": "export async function charge(order) {\n  return fetch('https://api.stripe.com/v1/charges');\n}\n",
}


def test_apps_and_flows_are_described_and_named(ask, git, write):
    write(SHOP)
    flow, app = ask("unnamed", kind="flow")[1], ask("unnamed", kind="app")[1]
    [way_in] = re.findall(r"\[(flow-\w+)#entry\] POST /orders", flow)
    [box] = re.findall(r"\[(system#[^\]]+)\]", app)
    assert "Reply 400 (if !req.body)" in flow and "paths begin with /orders" in app
    names = [{"node": way_in, "label": "Take an order"}, {"node": box, "label": "Shop", "summary": "Sells things."}]
    assert "Kept 2 of 2" in ask("post_label", labels=names)[1]
    assert ask("unnamed", kind="flow")[1] == "Every flow has a name."
    said = {box["id"]: box["llm_label"] for box in exported(git.root)[0]["nodes"] if "llm_label" in box}
    assert said == {f"{way_in}#entry": "Take an order", box: "Shop"}
    write({"src/app.ts": SHOP["src/app.ts"].replace("status(400)", "status(422)")})
    assert way_in in ask("unnamed", kind="flow")[1] and ask("unnamed", kind="app")[1] == "Every app has a name."
    assert ask("post_label", labels=[{"node": "flow-nope", "label": "Nope"}, {"node": box, "label": "`shop`"}])[0]


def test_names_from_a_store_without_keys_stay(ask, git, monkeypatch):
    [tell] = re.findall(r"fn-\w+", ask("callers", file="src/orders.ts", symbol="tell")[1].splitlines()[0])
    ask("post_label", labels=[{"node": tell, "label": "Tell"}])
    with contextlib.closing(sqlite3.connect(next(git.root.glob(".whorl/*.db")))) as db:
        db.executescript(
            "CREATE TABLE older AS SELECT node, agent, graph_rev, label, summary FROM labels;"
            " DROP TABLE labels; ALTER TABLE older RENAME TO labels;"
        )
    monkeypatch.setattr(updating, "MADE_BY", "other")
    [box] = [box for box in exported(git.root)[0]["nodes"] if "llm_label" in box]
    assert box["llm_label"] == "Tell" and "llm_old" not in box


def test_what_was_said_outlives_a_store_of_another_version(ask, finding, monkeypatch):
    name, boxes = finding
    ask("post_triage", finding=name, explanation="It waits.", cites=boxes)
    before = ask("query", sql="SELECT * FROM triage")
    monkeypatch.setattr(updating, "MADE_BY", "other")
    assert ask("query", sql="SELECT * FROM triage") == before
    assert json.loads(before[1].splitlines()[1].split("\t")[-1]) == boxes
