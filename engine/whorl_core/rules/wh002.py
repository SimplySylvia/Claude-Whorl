"""WH002: a loop whose condition nothing can change, so it never starts or never ends."""

import json

from .rule import Rule
from .turns import every_turn, stops_the_program


def _hits(db):
    """
    Find loops that only their condition can end, and where nothing changes what it reads.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each, by file and line.

    Notes
    -----
    ``while (enabled) { … break … }`` is a common way to write a loop that ends in its body, so a loop with any other way
    out is left alone. So is a loop in a generator, as in WH001.
    """
    loops = db.execute(
        "SELECT l.id, l.node, l.number, l.blocks, l.fixed FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.fixed != '[]' AND NOT n.generator ORDER BY n.file, l.first_line, l.id"
    ).fetchall()
    for loop, node, number, blocks, fixed in loops:
        head, *body = json.loads(blocks)
        if any(isinstance(to, str) for block in body for to, _ in block["next"]) or stops_the_program(db, node, number):
            continue
        names = " or ".join(json.loads(fixed))
        why = [
            "The condition reads only variables: {head}.",
            f"Nothing that can run during the loop gives {names} a new value.",
            "No break, return or throw leads out of the body.",
        ]
        yield every_turn(db, loop, f"nothing in the loop changes {names}", why)


RULE = Rule(
    "WH002",
    "Loop condition never changes",
    "high",
    (
        "A loop whose condition is false from the start never runs, so nothing hangs.",
        "An error thrown by a function it calls, or a process.exit in one, is not seen.",
    ),
    _hits,
)
"""The rule."""
