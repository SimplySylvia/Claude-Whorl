"""Run every rule on a map and write down what they find."""

import hashlib
import json

from ..layout.function import draw_function
from . import wh001, wh002, wh003, wh004
from .severity import reach_of, severity

RULES = (wh001.RULE, wh002.RULE, wh003.RULE, wh004.RULE)
"""Every rule, by id."""


def check(db):
    """
    Run every rule.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict
        What findings.json holds. The same map always gives the same findings, in the same order.
    """
    [revision] = db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
    return {
        "schema_version": 1,
        "graph_rev": revision,
        "rules": {rule.id: {"title": rule.title, "limits": list(rule.limits)} for rule in RULES},
        "findings": [_finding(db, rule, hit) for rule in RULES for hit in rule.hits(db)],
    }


def _finding(db, rule, hit):
    """
    Write down one hit.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    rule : rule.Rule
        The rule.
    hit : rule.Hit
        Where it fires.

    Returns
    -------
    dict
        The finding, as findings.json holds it.
    """
    file, reach = hit.picture["graph"]["file"], reach_of(hit.picture["graph"]["file"])
    cause = next(mark for mark in hit.marks if mark["kind"] == "cause")
    return {
        "id": _fingerprint(db, rule.id, hit.loop),
        "rule": rule.id,
        "title": rule.title,
        "at": f"{file}:{cause['line']}",
        "loop": hit.picture["graph"]["id"],
        "stack": _stack(db, hit.picture),
        "path": [{"node": node, "text": text} for node, text in hit.path],
        "why": hit.why,
        "confidence": hit.confidence,
        "reach": reach,
        "base_severity": rule.base,
        "severity": severity(rule.base, reach, hit.confidence),
        "status": "open",
        "is_new": False,
        "marks": [{"file": file, **mark} for mark in hit.marks],
    }


def _fingerprint(db, rule, loop):
    """
    Make the id a finding keeps while its code stays the same.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    rule : str
        The rule's id.
    loop : str
        The loop's id.

    Returns
    -------
    str
        ``wh-`` and 12 hexadecimal digits. Moving the code doesn't change it. Changing the loop does.
    """
    [blocks] = db.execute("SELECT blocks FROM loops WHERE id = ?", (loop,)).fetchone()
    code = json.dumps([{key: value for key, value in block.items() if key != "lines"} for block in json.loads(blocks)])
    return "wh-" + hashlib.sha256("\0".join((rule, loop, code)).encode("utf-8", "surrogateescape")).hexdigest()[:12]


def _stack(db, picture):
    """
    List the boxes that a finding about a loop lights on each picture.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    picture : dict
        The loop's picture.

    Returns
    -------
    list of dict
        The box of the loop on its function's picture, then the boxes on its own.
    """
    loop, home = picture["graph"]["id"], picture["graph"]["code_of"]
    function = draw_function(db, home.removeprefix("fn-"))
    links = {loop, f"{loop}#head"}
    lit = [box["id"] for box in function["nodes"] if links & {*box.get("opens", ()), box.get("same_as")}]
    above = [{"graph": home, "nodes": lit}] if lit else []
    return [*above, {"graph": loop, "nodes": picture["loop"]["witnesses"]["L3"]}]
