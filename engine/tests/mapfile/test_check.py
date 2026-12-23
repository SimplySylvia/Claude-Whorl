"""The checks on a map, on every way of breaking one."""

import copy

import pytest
from tiny_map import FINDINGS, GRAPH

from whorl_core.mapfile.check import check_findings, check_graph


def edited(source, change):
    """
    Copy a map file and change the copy.

    Parameters
    ----------
    source : dict
        `GRAPH` or `FINDINGS`.
    change : callable
        Takes the copy and changes it in place.

    Returns
    -------
    dict
        The changed copy.
    """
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
    """
    Make a change to the map's one finding.

    Parameters
    ----------
    **fields
        The fields to set.

    Returns
    -------
    callable
        A change for `edited`.
    """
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
