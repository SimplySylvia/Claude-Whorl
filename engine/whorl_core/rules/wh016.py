"""WH016: a loop that tries again with no time limit on the request, or with the same waits for everybody."""

from .retries import RANDOM, retries, retry_hit
from .rule import Rule

DEEPEST = 3
"""How many functions of the repo are followed to find a random number."""


def _hits(db):
    """
    Find the retries that may hang, and those that all come back at the same moment.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop. It is less sure when only the waits are the same, which matters when many try at once.
    """
    for clue in retries(db):
        data, why = clue.data, []
        hangs = data["web"] is not None and not data["limited"]
        together = data["waits"] and not data["random"] and len(clue.lines) > 2 and not _is_random(db, clue.node, data["calls"])
        if hangs:
            why.append(f"The request on L{clue.lines[1]} has no time limit, so no answer means no other try.")
        if together:
            why.append(f"The wait on L{clue.lines[2]} has nothing random in it, so all who failed together try together.")
        if hangs:
            yield retry_hit(db, clue, clue.lines[1], "no time limit on the request", why)
        elif together:
            yield retry_hit(db, clue, clue.lines[2], "the same wait for everybody", why, "low")


def _is_random(db, node, numbers, deepest=DEEPEST):
    """
    Tell whether some calls lead to a random number.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The id of the function they are in.
    numbers : list of int or None
        Their numbers. None for every call of the function.
    deepest : int, optional
        How many functions to follow.

    Returns
    -------
    bool
        Whether one of them, or of those they lead to, has a name such as ``Math.random`` or ``withJitter``.
    """
    rows = db.execute("SELECT number, name, to_node FROM calls WHERE caller = ? ORDER BY number", (node,)).fetchall()
    rows = [row for row in rows if numbers is None or row[0] in numbers]
    if any(RANDOM.search(name) for _, name, _ in rows):
        return True
    return deepest > 0 and any(to and to != node and _is_random(db, to, None, deepest - 1) for _, _, to in rows)


RULE = Rule(
    "WH016",
    "Retry with no time limit, or the same wait for everybody",
    "med",
    (
        "Few may ever try at the same moment, and then the same wait does no harm.",
        "The time limit may be set for every request in one place.",
    ),
    _hits,
)
"""The rule."""
