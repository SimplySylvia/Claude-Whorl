"""WH012b: a loop that tries the same thing again right after a failure, without waiting."""

from .retries import retries, retry_hit
from .rule import Rule


def _hits(db):
    """
    Find the retries that don't wait.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop. One that tries something else each time, or only goes on after one kind of error, is left out.
    """
    for clue in retries(db):
        if clue.data["waits"] or clue.data["picky"] or not clue.data["same"]:
            continue
        caught = clue.lines[0]
        why = [f"The catch on L{caught} leads back to the start after any error.", "Nothing in the loop lets time pass."]
        yield retry_hit(db, clue, caught, "no wait before the next try", why)


RULE = Rule(
    "WH012b",
    "Retry with no wait",
    "med",
    (
        "What it calls may wait by itself before it fails.",
        "It may only guard against a failure that is over at once.",
    ),
    _hits,
)
"""The rule."""
