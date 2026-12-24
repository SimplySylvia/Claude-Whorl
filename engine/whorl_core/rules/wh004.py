"""WH004: code in a loop that can never run."""

import json

from ..layout.loop import draw_loop
from .boxes import box_at
from .rule import Hit, Rule


def _hits(db):
    """
    Find loops with code that nothing leads to.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop, by file and line. Its path leads through everything that shuts code off.
    """
    loops = db.execute(
        "SELECT l.id, l.dead FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.dead != '[]' ORDER BY n.file, l.first_line, l.id"
    ).fetchall()
    for loop, dead in loops:
        yield _hit(db, loop, json.loads(dead))


def _hit(db, loop, dead):
    """
    Show what shuts code off, and the code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        The loop's id.
    dead : list of dict
        The code that can't run, as the store holds it.

    Returns
    -------
    rule.Hit
        The hit.
    """
    picture = draw_loop(db, loop)
    path, marks, why = [], [], []
    for code in dead:
        shut, first, last = code["lines"]
        after = code["why"] == "after"
        said = "nothing after this runs" if after else f"{code['why']} always says the same"
        path.append((box_at(picture, shut)["id"], said))
        marks.append({"line": shut, "kind": "cause", "step": len(path), "note": said})
        marks.append({"line": first, "end_line": last, "kind": "effect", "step": len(path), "note": "never runs"})
        ends = "Every way through the code before it leaves" if after else f"The condition is always the same: {code['why']}"
        why.append(f"{ends} (L{shut}), so this never runs: {code['text']} (L{first}).")
    return Hit(loop, picture, path, why, marks)


RULE = Rule(
    "WH004",
    "Code that can never run",
    "low",
    ("It may be switched off on purpose for a while.",),
    _hits,
)
"""The rule."""
