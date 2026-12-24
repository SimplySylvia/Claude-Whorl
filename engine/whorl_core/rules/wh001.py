"""WH001: a loop that nothing can leave."""

import json

from ..layout.loop import draw_loop
from .rule import Hit, Rule

ENDS = {"out", "return", "throw"}
"""Where a way out of a loop leads, as `facts.blocks.loop_blocks` names it."""


def _hits(db):
    """
    Find loops with no way out.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    Hit
        One for each, by file and line.

    Notes
    -----
    A loop in a generator is left out: it stops at each ``yield``, and the code that reads from it decides when to go on.
    """
    loops = db.execute(
        "SELECT l.id, l.node, l.number, l.first_line, l.last_line, l.blocks FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.number IS NOT NULL AND NOT n.generator ORDER BY n.file, l.first_line, l.id"
    ).fetchall()
    for loop, node, number, first, last, blocks in loops:
        if any(to in ENDS for block in json.loads(blocks) for to, _ in block["next"]) or _stops_the_program(db, node, number):
            continue
        yield _hit(loop, draw_loop(db, loop), first, last)


def _stops_the_program(db, node, number):
    """
    Tell whether a loop ends the whole program.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The id of the function it is in.
    number : int
        Its number there.

    Returns
    -------
    bool
        Whether it, or a loop inside it, calls ``process.exit``.
    """
    inside = "WITH RECURSIVE part(n) AS (SELECT ? UNION SELECT number FROM loops, part WHERE node = ? AND inside = n)"
    exits = " SELECT 1 FROM calls WHERE caller = ? AND name = 'process.exit' AND loop IN (SELECT n FROM part)"
    return db.execute(inside + exits, (number, node, node)).fetchone() is not None


def _hit(loop, picture, first, last):
    """
    Show how every turn of a loop leads to the next.

    Parameters
    ----------
    loop : str
        Its id.
    picture : dict
        Its picture.
    first, last : int
        Its first and last line.

    Returns
    -------
    Hit
        The hit.
    """
    boxes = {box["id"]: box for box in picture["nodes"]}
    head = picture["nodes"][1]
    path = [(head["id"], f"{head['label']} with no break, return or throw inside")]
    marks = [{"line": first, "kind": "cause", "step": 1, "note": "no break, return or throw inside"}]
    ways = [wire["from"] for wire in picture["edges"] if wire["to"] == head["id"] and wire["kind"] in ("back", "continue")]
    for box in dict.fromkeys(ways):
        if box != head["id"]:
            path.append((box, f"{boxes[box]['label']} leads back to the start"))
            marks.append({"line": boxes[box]["lines"][-1], "kind": "effect", "step": len(path), "note": f"back to L{first}"})
    marks.append({"line": first, "end_line": last, "kind": "span"})
    why = [f"The condition never ends it: {head['label']} (L{first}).", "No break, return or throw leads out of the body."]
    return Hit(loop, picture, path, why, marks)


RULE = Rule(
    "WH001",
    "Loop with no reachable exit",
    "high",
    (
        "A worker main loop may be meant to run forever; the rule still fires because shutdown cannot drain it.",
        "An error thrown by a function it calls, or a process.exit in one, is not seen.",
    ),
    _hits,
)
"""The rule."""
