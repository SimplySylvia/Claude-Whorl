"""WH011: a file that many files need, and that needs many files itself."""

from ..imports.around import draw_hub
from ..imports.hubs import hubs
from .rule import Hit, Rule


def _hits(db):
    """
    Show each file in the middle of many others.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each file.
    """
    for hub in hubs(db):
        picture = draw_hub(hub)
        middle = picture["nodes"][0]["id"]
        path = [
            (middle, f"{len(hub.before)} files import {hub.file}"),
            (middle, f"{hub.file} imports {len(hub.after)} files itself"),
        ]
        note = f"{len(hub.before)} files need it, and it needs {len(hub.after)}"
        marks = [{"file": hub.file, "line": 1, "kind": "cause", "step": 1, "note": note}]
        why = [
            f"{len(hub.before)} files need this one, and it needs {len(hub.after)} others.",
            "Both are more than in 95 of 100 files of this repo.",
            "So a change in many places can reach it, and through it many other places.",
        ]
        yield Hit(picture, path, why, marks, "high", "hub")


RULE = Rule(
    "WH011",
    "A file in the middle of everything",
    "low",
    ("It may be the place where the parts of the app are put together, which has to know them all.",),
    _hits,
)
"""The rule."""
