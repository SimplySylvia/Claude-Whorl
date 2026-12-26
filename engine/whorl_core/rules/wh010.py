"""WH010: files that import each other in a circle."""

from ..imports.circles import circles
from ..imports.draw import draw_circle
from .rule import Hit, Rule

USES = {
    "load": "needs it while it loads",
    "later": "needs it in its functions",
    "passes": "passes it on",
    "runs": "only makes it run",
    "first": "loads it as a part of its package",
}
"""What to say of each use of an import."""


def _hits(db):
    """
    Show each circle.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each group of files that can all reach each other.
    """
    for circle in circles(db):
        picture, early = draw_circle(circle), circle.early
        path, marks = [], []
        for number, (box, step) in enumerate(zip(picture["nodes"], circle.way, strict=True), 1):
            path.append((box["id"], f"{step.file} imports {step.to} (L{step.line}) and {USES[step.use]}"))
            marks.append({"file": step.file, "line": step.line, "kind": "cause", "step": number, "note": USES[step.use]})
        why = [f"{len(path)} files import each other in a circle, so none of them can load without the others."]
        if circle.files > len(path):
            why.append(f"This is the shortest way round. In all, {circle.files} files can reach each other.")
        if early:
            why.append(
                f"{early.file} uses {early.to} while it loads. When {early.to} is loaded first, what it asks for isn't there yet."
            )
        elif any(step.use == "first" for step in circle.way):
            why.append("None of them asks for anything before it is there.")
        else:
            why.append("Each one only uses the next in its functions, which run after everything has loaded.")
        yield Hit(picture, path, why, marks, "high" if early else "low", "circle")


RULE = Rule(
    "WH010",
    "Files that import each other in a circle",
    "med",
    (
        "It may always be the same file that is loaded first, and then nothing is missing.",
        "TypeScript may leave out an import on the way that only stands for a type.",
    ),
    _hits,
)
"""The rule."""
