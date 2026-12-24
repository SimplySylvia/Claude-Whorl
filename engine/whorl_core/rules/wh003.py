"""WH003: a loop that changes the list it goes over, so a turn is skipped or done twice."""

import json

from ..layout.loop import draw_loop
from .rule import Hit, Rule


def _hits(db):
    """
    Find loops that take from the list they go over, or put its items in another order.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop, by file and line. Its path leads through every change.
    """
    loops = db.execute(
        "SELECT l.id, l.node, l.changes FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.changes != '[]' ORDER BY n.file, l.first_line, l.id"
    ).fetchall()
    for loop, node, changes in loops:
        changes = json.loads(changes)
        calls = [
            db.execute("SELECT name, line FROM calls WHERE caller = ? AND number = ?", (node, change["call"])).fetchone()
            for change in changes
        ]
        yield _hit(db, loop, calls, "med" if any(change["sure"] for change in changes) else "low")


def _hit(db, loop, calls, confidence):
    """
    Show where a loop changes its list.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        Its id.
    calls : list of tuple of (str, int)
        The name and the line of each call that changes it.
    confidence : str
        How sure that is.

    Returns
    -------
    rule.Hit
        The hit.
    """
    [first, last] = db.execute("SELECT first_line, last_line FROM loops WHERE id = ?", (loop,)).fetchone()
    picture = draw_loop(db, loop)
    head = picture["nodes"][1]
    name = calls[0][0].rpartition(".")[0]
    path = [(head["id"], f"{head['label']} goes over {name}")]
    marks = [{"line": first, "kind": "effect", "step": 1, "note": f"goes over {name}"}]
    for called, line in calls:
        path.append((_box_at(picture, line)["id"], f"{called}() changes it"))
        marks.append({"line": line, "kind": "cause", "step": len(path), "note": f"changes {name}"})
    marks.append({"line": first, "end_line": last, "kind": "span"})
    why = [f"{head['label']} (L{first}) reads {name} itself on every turn, not a copy of it."]
    why += [f"{called}() (L{line}) moves or takes away items, and the loop goes on after it." for called, line in calls]
    return Hit(loop, picture, path, why, marks, confidence)


def _box_at(picture, line):
    """
    Find the box that a line of a loop is drawn in.

    Parameters
    ----------
    picture : dict
        The loop's picture.
    line : int
        The line.

    Returns
    -------
    dict
        The smallest box that has it. The loop's head when none does.
    """
    boxes = [box for box in picture["nodes"][1:] if box.get("lines") and box["lines"][0] <= line <= box["lines"][-1]]
    return min(boxes, key=lambda box: box["lines"][-1] - box["lines"][0], default=picture["nodes"][1])


RULE = Rule(
    "WH003",
    "List changed while looping over it",
    "med",
    (
        "Taking away something the loop has already passed, or won't reach, may be meant.",
        "The name may stand for something that isn't a list and only has a method with the same name.",
    ),
    _hits,
)
"""The rule."""
