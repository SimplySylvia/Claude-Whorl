"""Run every rule on a map and write down what they find."""

import hashlib
import json
from collections import Counter

from ..layout.function import draw_function
from ..mapfile.graph_links import picture_of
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
    findings, times = [], Counter()
    for rule in rules:
        for hit in rule.hits(db):
            if wanted[rule.id].covers(hit.picture["graph"]["file"]):
                words = _fingerprint(db, rule.id, hit)
                times[words] += 1
                findings.append(_finding(db, rule, hit, wanted[rule.id].base, _id(words, times[words])))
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
        counts when it is on the line of a cause or the first line of the loop or function, or right above one of them.
    """
    if finding["id"] in dismissed:
        said = dismissed[finding["id"]]
        return {"reason": REASONS[said["reason"]], "note": said["note"], "by": said["by"]}
    first = _code(db, finding["stack"][-1]["graph"])[0]
    causes = [(mark["file"], mark["line"]) for mark in finding["marks"] if mark["kind"] == "cause"]
    for file in dict.fromkeys(file for file, _ in causes):
        lines = {first, *(line for other, line in causes if other == file)}
        notes = db.execute("SELECT first_line, last_line, rules, reason FROM notes WHERE file = ? ORDER BY first_line", (file,))
        for start, end, rules, reason in notes:
            if reason and finding["rule"] in json.loads(rules) and lines & {start, end + 1}:
                return {"reason": "Ignored in the code", "note": reason, "by": f"a comment on line {start}"}
    return None


def _finding(db, rule, hit, base, name):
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
    name : str
        The finding's id.

    Returns
    -------
    dict
        The finding, as findings.json holds it.
    """
    file, reach = hit.picture["graph"]["file"], reach_of(hit.picture["graph"]["file"])
    cause = next(mark for mark in hit.marks if mark["kind"] == "cause")
    here = hit.picture["graph"]["id"]
    return {
        "id": name,
        "rule": rule.id,
        "title": rule.title,
        "at": f"{file}:{cause['line']}",
        **({"loop": here} if here.startswith("lp-") else {}),
        "stack": _stack(db, hit),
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


def _code(db, picture):
    """
    Look up the code that a picture shows.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    picture : str
        The picture's id.

    Returns
    -------
    first_line : int
        Where it starts.
    hash : str
        Changes when the code does, not when it moves. Both are None for a picture of several files.
    """
    kind, _, name = picture.partition("-")
    table = {"lp": "loops", "fn": "nodes"}.get(kind)
    if table is None:
        return None, None
    return db.execute(f"SELECT first_line, hash FROM {table} WHERE id = ?", (name,)).fetchone()


def _fingerprint(db, rule, hit):
    """
    Say what a finding is about, in words that stay the same while its code does.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    rule : str
        The rule's id.
    hit : rule.Hit
        Where it fires.

    Returns
    -------
    tuple of str
        The rule, the picture without its layer, and a hash of the code. Moving the code doesn't change them.
    """
    picture = hit.picture["graph"]["id"]
    return rule, picture.removeprefix("lp-"), hit.code or _code(db, picture)[1]


def _id(words, time):
    """
    Make the id of a finding.

    Parameters
    ----------
    words : tuple of str
        As `_fingerprint` gives them.
    time : int
        How many findings have had these words so far, this one included. The same code can be in a function twice.

    Returns
    -------
    str
        ``wh-`` and 12 hexadecimal digits.
    """
    words = (*words, str(time)) if time > 1 else words
    return "wh-" + hashlib.sha256("\0".join(words).encode("utf-8", "surrogateescape")).hexdigest()[:12]


def _stack(db, hit):
    """
    List the boxes that a finding lights on each picture.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    hit : rule.Hit
        Where it fires.

    Returns
    -------
    list of dict
        For a loop, its box on its function's picture and then the boxes on its own. For any other picture, the boxes of the path,
        and the same for the function's when the hit has one.
    """
    here = hit.picture["graph"]["id"]
    if not here.startswith("lp-"):
        pictures = [here, *([hit.code_in["graph"]["id"]] if hit.code_in else [])]
        lit = {name: list(dict.fromkeys(node for node, _ in hit.path if picture_of(node) == name)) for name in pictures}
        return [{"graph": name, "nodes": nodes} for name, nodes in lit.items()]
    home = hit.picture["graph"]["code_of"]
    function = draw_function(db, home.removeprefix("fn-"))
    links = {here, f"{here}#head"}
    lit = [box["id"] for box in function["nodes"] if links & {*box.get("opens", ()), box.get("same_as")}]
    above = [{"graph": home, "nodes": lit}] if lit else []
    return [*above, {"graph": here, "nodes": hit.picture["loop"]["witnesses"]["L3"]}]
