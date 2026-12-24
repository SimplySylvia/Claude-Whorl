"""WH001: a loop that nothing can leave."""

import json

from .rule import Rule
from .turns import every_turn, stops_the_program

WHY = ["The condition never ends it: {head}.", "No break, return or throw leads out of the body."]
"""The facts that match."""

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
        "SELECT l.id, l.node, l.number, l.blocks FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.number IS NOT NULL AND NOT n.generator ORDER BY n.file, l.first_line, l.id"
    ).fetchall()
    for loop, node, number, blocks in loops:
        if any(to in ENDS for block in json.loads(blocks) for to, _ in block["next"]) or stops_the_program(db, node, number):
            continue
        yield every_turn(db, loop, "no break, return or throw inside", WHY)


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
