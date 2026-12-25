"""WH012a: a loop that tries again after a failure, for ever."""

from .retries import look, retries, retry_hit
from .rule import Rule


def _hits(db):
    """
    Find the retries that nothing stops.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop. One that other code may stop, as with ``while (!this.closed)``, is meant to go on.
    """
    for clue in retries(db):
        if clue.data["capped"] or clue.data["ends"] or clue.data["stopped"]:
            continue
        [first] = db.execute("SELECT first_line FROM loops WHERE id = ?", (clue.loop,)).fetchone()
        why = [f"Nothing on L{first} or in a branch that leaves the loop counts the tries or looks at the clock."]
        why.append(f"The catch on L{clue.lines[0]} leads back to the start.")
        yield retry_hit(db, clue, first, "no limit on how often", why)


RULE = Rule(
    "WH012a",
    "Retry with no limit",
    "high",
    (
        "It may be meant to try for as long as the program runs, as when a worker connects.",
        "What it calls may count the tries itself and then throw another kind of error.",
    ),
    _hits,
    look=look,
)
"""The rule."""
