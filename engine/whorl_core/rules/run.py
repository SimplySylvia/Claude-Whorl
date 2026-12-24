"""Run every rule on a map and write down what they find."""

import hashlib
import json

from ..layout.function import draw_function
from .dismissed import REASONS
from .registry import RULES
from .severity import reach_of, severity
from .settings import choices


def check(db, wanted=None, dismissed=None):
    """
    Run every rule that is on.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    wanted : dict of str to settings.Choice, optional
        What the team wants from each rule, by id. By default, each is as it comes.
    dismissed : dict of str to dict, optional
        What the team dismissed, from `dismissed.read_dismissed`.

    Returns
    -------
    dict
        What findings.json holds. The same map and settings always give the same findings, in the same order.
    """
    wanted = choices({}) if wanted is None else wanted
    rules = [rule for rule in RULES if wanted[rule.id].on]
    [revision] = db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
    findings = [
        _finding(db, rule, hit, wanted[rule.id].base)
        for rule in rules
        for hit in rule.hits(db)
        if wanted[rule.id].covers(hit.picture["graph"]["file"])
    ]
    for finding in findings:
        said = _said(db, finding, dismissed or {})
        if said is not None:
            finding.update(status="dismissed", dismiss=said)
    return {
        "schema_version": 1,
        "graph_rev": revision,
        "rules": {rule.id: {"title": rule.title, "limits": list(rule.limits)} for rule in rules},
        "findings": findings,
    }


def notes_without_effect(db):
    """
    Find the notes in the code that say nothing Whorl can use.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of str
        One line for each, with where it is and what is wrong.
    """
    known, out = {rule.id for rule in RULES}, []
    for file, line, rules, reason in db.execute("SELECT file, first_line, rules, reason FROM notes ORDER BY file, first_line"):
        rules = json.loads(rules)
        strange = [rule for rule in rules if rule not in known]
        if not rules or strange:
            what = f"there is no rule {strange[0]}" if strange else "it names no rule"
            out.append(f"{file}:{line}: whorl-ignore: {what}")
        if not reason:
            out.append(f'{file}:{line}: whorl-ignore does nothing without a reason, such as WH001: reason="ends in a worker"')
    return out


def _said(db, finding, dismissed):
    """
    Find what a person said about a finding.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    finding : dict
        The finding.
    dismissed : dict of str to dict
        As in `check`.

    Returns
    -------
    dict or None
        ``reason``, ``note`` and ``by``, as findings.json holds them. None when nobody said anything. A note in the code
        counts when it is on the line of a cause or the loop's first line, or right above one of them.
    """
    if finding["id"] in dismissed:
        said = dismissed[finding["id"]]
        return {"reason": REASONS[said["reason"]], "note": said["note"], "by": said["by"]}
    [first] = db.execute("SELECT first_line FROM loops WHERE id = ?", (finding["loop"].removeprefix("lp-"),)).fetchone()
    lines = {first, *(mark["line"] for mark in finding["marks"] if mark["kind"] == "cause")}
    file = finding["marks"][0]["file"]
    notes = db.execute("SELECT first_line, last_line, rules, reason FROM notes WHERE file = ? ORDER BY first_line", (file,))
    for start, end, rules, reason in notes:
        if reason and finding["rule"] in json.loads(rules) and lines & {start, end + 1}:
            return {"reason": "Ignored in the code", "note": reason, "by": f"a comment on line {start}"}
    return None


def _finding(db, rule, hit, base):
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
    base : str
        How bad the team finds it, before it is weighed.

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
        "base_severity": base,
        "severity": severity(base, reach, hit.confidence),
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
    [code] = db.execute("SELECT hash FROM loops WHERE id = ?", (loop,)).fetchone()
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
