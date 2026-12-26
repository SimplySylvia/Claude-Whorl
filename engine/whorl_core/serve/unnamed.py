"""``unnamed``: what on the map has no friendly name yet, with the facts to make one from."""

from ..store.words import labels_of
from .tool import Tool

MOST = 40
"""How many are given at once."""


def answer(chart, kind, limit=25):
    """
    List what has no name.

    Parameters
    ----------
    chart : tool.Map
        The map.
    kind : str
        ``app``, ``flow`` or ``function``.
    limit : int, optional
        How many to give.

    Returns
    -------
    str
        One for each, with the id to name it by, and how many are left after these.
    """
    named = {node: said.key for node, said in labels_of(chart.db).items()}
    waiting = [thing for thing in chart.things(kind) if named.get(thing.box) != thing.key]
    if not waiting:
        return f"Every {kind} has a name."
    lines = [f"[{thing.box}] {thing.about}" for thing in waiting[:limit]]
    left = len(waiting) - len(lines)
    return "\n".join([*lines, f"({left} more after these)" if left else "(these are all)"])


TOOL = Tool(
    "unnamed",
    "List the apps, flows or functions that have no friendly name yet, or whose code changed since they got one, with what is known"
    " of each. Functions that are called from the most places come first. For giving names with post_label.",
    {
        "kind": {"enum": ["app", "flow", "function"], "description": "What to list."},
        "limit": {"type": "integer", "minimum": 1, "maximum": MOST, "description": "How many, 25 unless you say otherwise."},
    },
    ("kind",),
    answer,
)
