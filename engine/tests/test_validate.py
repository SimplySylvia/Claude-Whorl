"""`whorl validate`, on a two-box map and on every way of breaking it."""

import copy
import json
import subprocess
from pathlib import Path

import pytest

from whorl_core.validate import check_findings, check_graph

WHORL = Path(__file__).resolve().parent.parent / "whorl"

GRAPH = {
    "schema_version": 1,
    "graph_rev": "1",
    "app": {"name": "Tiny"},
    "graphs": [
        {"id": "system", "title": "Tiny", "layer": "L0", "kind": "system"},
        {"id": "lp-a", "title": "while (true)", "layer": "L3", "kind": "loop",
         "regions": [{"id": "r", "title": "Body", "nodes": ["lp-a#body"], "source": "// #region body"}]},
    ],
    "nodes": [
        {"id": "system#web", "kind": "service", "label": "Web", "pos": {"x": 0, "y": 0}, "opens": ["lp-a"]},
        {"id": "lp-a#head", "kind": "loop-head", "label": "while (true)", "pos": {"x": 0, "y": 0}, "lines": [2]},
        {"id": "lp-a#body", "kind": "block", "label": "sleep(500)", "pos": {"x": 0, "y": 1}, "lines": [3], "tags": ["wait"]},
    ],
    "edges": [
        {"from": "lp-a#head", "to": "lp-a#body", "kind": "next", "source": "static"},
        {"from": "lp-a#body", "to": "lp-a#head", "kind": "back", "source": "static"},
    ],
    "loops": [{"id": "lp-a", "kind": "poll", "witnesses": {"L3": ["lp-a#head", "lp-a#body"]}, "exits": [], "async": "async"}],
    "machines": [],
    "sources": {"web/a.ts": {"start_line": 1, "lines": ["function a() {", "  while (true) {", "    sleep(500);", "  }", "}"]}},
}
FINDINGS = {
    "schema_version": 1,
    "graph_rev": "1",
    "rules": {"WH001": {"title": "Loop with no reachable exit", "limits": ["A main loop may be meant to run forever."]}},
    "findings": [{
        "id": "wh-0001", "rule": "WH001", "title": "Loop with no reachable exit", "at": "web/a.ts:2", "loop": "lp-a",
        "stack": [{"graph": "lp-a", "nodes": ["lp-a#head", "lp-a#body"]}],
        "path": [{"node": "lp-a#head", "text": "while (true)"}, {"node": "lp-a#body", "text": "back to the top"}],
        "why": ["The condition is the literal true (L2)."], "confidence": "high", "reach": "entry",
        "base_severity": "high", "severity": "high", "status": "open", "is_new": False,
        "marks": [{"file": "web/a.ts", "line": 2, "col_start": 9, "col_end": 13, "kind": "cause", "step": 1}],
    }],
}


def edited(source, change):
    out = copy.deepcopy(source)
    change(out)
    return out


def test_a_good_map_has_no_problems():
    assert check_graph(GRAPH) == []
    assert check_findings(FINDINGS, GRAPH) == []


@pytest.mark.parametrize("change, message", [
    (lambda g: g.pop("nodes"), "has no nodes"),
    (lambda g: g["nodes"][0].update(colour="red"), "nodes[0].colour: isn't a known field"),
    (lambda g: g["nodes"][0].update(kind="thing"), "nodes[0].kind"),
    (lambda g: g["nodes"].append(g["nodes"][0]), "system#web is there twice"),
    (lambda g: g["nodes"][0].update(opens=["lp-b"]), "no graph is called lp-b"),
    (lambda g: g["nodes"][0].update(id="gone#web"), "no graph is called gone"),
    (lambda g: g["edges"][0].update(to="lp-a#gone"), "no box is called lp-a#gone"),
    (lambda g: g["edges"][0].update(to="system#web"), "joins two graphs"),
    (lambda g: g["loops"][0]["exits"].append("lp-a#gone"), "no box is called lp-a#gone"),
    (lambda g: g["graphs"][1]["regions"][0].update(nodes=["system#web"]), "is on another graph"),
    (lambda g: g.update(changed=["lp-a#gone"]), "no box is called lp-a#gone"),
    (lambda g: g.update(runtime={"source": "x", "window": "24 h", "metrics": [
        {"node": "system#gone", "p95_ms": 1, "calls_per_s": 1, "error_pct": 0}]}), "no box is called system#gone"),
    (lambda g: g["machines"].append({"id": "lp-a", "carrier": "x", "score": 5, "initial": "a", "states": [{"name": "a"}],
                                     "transitions": [{"from": "a", "to": "b", "guarded": True}]}), "no state is called b"),
])
def test_a_broken_graph_says_what_is_wrong(change, message):
    assert any(message in line for line in check_graph(edited(GRAPH, change)))


def finding(**fields):
    return lambda f: f["findings"][0].update(fields)


@pytest.mark.parametrize("change, message", [
    (finding(path=[]), "path: needs at least 1"),
    (lambda f: f["findings"][0].pop("path"), "has no path"),
    (finding(marks=[{"file": "web/a.ts", "line": 3, "kind": "effect"}]), "has no cause mark"),
    (finding(marks=[]), "marks: needs at least 1"),
    (finding(rule="LM001"), "doesn't match"),
    (finding(rule="WH002"), "rule WH002 isn't in rules"),
    (finding(loop="lp-b"), "no loop is called lp-b"),
    (finding(status="dismissed"), "dismissed with no reason"),
    (finding(path=[{"node": "lp-a#gone", "text": "x"}]), "no box is called lp-a#gone"),
    (finding(stack=[{"graph": "system", "nodes": ["lp-a#head"]}]), "isn't on graph system"),
    (finding(triage={"agent": "Auditor", "explanation": "x", "cites": ["lp-a#gone"]}), "no box is called lp-a#gone"),
    (finding(fix="write a cap"), "isn't a known field"),
    (lambda f: f.update(graph_rev="2"), "findings.json is for map 2"),
    (lambda f: f["findings"][0]["marks"][0].update(col_end=99), "runs past the end of the line"),
    (lambda f: f["findings"][0]["marks"][0].update(step=9), "shows step 9"),
    (lambda f: f["findings"][0]["marks"][0].pop("col_end"), "both col_start and col_end"),
])
def test_a_broken_finding_says_what_is_wrong(change, message):
    assert any(message in line for line in check_findings(edited(FINDINGS, change), GRAPH))


def run(folder, cwd=None):
    return subprocess.run([str(WHORL), "validate", str(folder)], capture_output=True, text=True, encoding="utf-8", cwd=cwd)


def write(folder, graph=GRAPH, findings=FINDINGS):
    (folder / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    (folder / "findings.json").write_text(json.dumps(findings), encoding="utf-8")


def test_the_command_passes_a_good_folder(tmp_path):
    write(tmp_path)
    done = run(tmp_path)
    assert (done.returncode, done.stderr) == (0, "")
    assert "2 pictures, 3 boxes, 1 finding" in done.stdout


def test_the_command_fails_a_bad_folder_and_names_the_file(tmp_path):
    write(tmp_path, findings={**FINDINGS, "graph_rev": "9"})
    done = run(tmp_path)
    assert done.returncode == 1
    assert "✗ findings.json: 1 problem\n" in done.stderr


def test_a_missing_or_unreadable_file_is_a_plain_message(tmp_path):
    assert "graph.json: is missing" in run(tmp_path).stderr
    (tmp_path / "graph.json").write_text('{"a": ', encoding="utf-8")
    done = run(tmp_path)
    assert "isn't JSON" in done.stderr and "Traceback" not in done.stderr


def test_a_file_in_the_working_folder_cant_replace_a_module(tmp_path):
    write(tmp_path)
    (tmp_path / "json.py").write_text("raise SystemExit('hijacked')", encoding="utf-8")
    assert run(tmp_path, cwd=tmp_path).returncode == 0


def test_shopfront_fixture_passes():
    folder = WHORL.parent.parent / "fixtures" / "shopfront"
    done = subprocess.run([WHORL, "validate", folder], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "22 pictures, 144 boxes, 19 findings" in done.stdout
