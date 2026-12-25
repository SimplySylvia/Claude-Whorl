"""Check that everything the Auditor reports is on the map."""

import re

from ..serve.claims import picture_at
from ..serve.tool import CantAnswer
from ..store.words import triage_of

FINDING = re.compile(r"\bwh-[0-9a-f]+\b")
BOX = re.compile(r"\b(?:fn|lp)-[0-9a-f]{8,}#[\w./:=-]+")
NOT_DONE = re.compile(r"\bnot explained\b", re.IGNORECASE)
HEAD = re.compile(r"^\W*Explained: \d+ of \d+\W*$")
ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s")

MOST = 8
"""How many problems are named."""


def problems(db, findings, words):
    """
    Find what a report says without showing where, or about something that isn't there.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    findings : list of dict
        Every finding there is now.
    words : str
        The report.

    Returns
    -------
    list of str
        One line for each problem.
    """
    known, said, out = {one["id"] for one in findings}, triage_of(db), []
    for part in _parts(words):
        ids, boxes = FINDING.findall(part), BOX.findall(part)
        if not ids and not boxes:
            out.append(f'names no finding: "{part[:80]}"')
        for name in ids:
            if name not in known:
                out.append(f"no finding is called {name}")
            elif name not in said and not NOT_DONE.search(part):
                out.append(f"{name} has no explanation yet: keep one with post_triage, or say that it is not explained")
        for box in boxes:
            try:
                picture_at(db, box.rstrip(".:"))
            except CantAnswer:
                out.append(f"no box is called {box}")
    return list(dict.fromkeys(out))


def _parts(words):
    """
    Split a report into the things it says.

    Parameters
    ----------
    words : str
        The report.

    Returns
    -------
    list of str
        Each item of a list and each paragraph. The line with the count, and the marks around a block, aren't there.
    """
    parts, going = [], False
    for line in words.splitlines():
        if not line.strip() or line.startswith("```") or HEAD.match(line):
            going = False
        elif going and not ITEM.match(line):
            parts[-1] += " " + line.strip()
        else:
            parts.append(line.strip())
            going = True
    return parts
