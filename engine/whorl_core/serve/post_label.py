"""``post_label``: give a function or a loop a name that a person would use."""

from ..store.words import say
from .claims import AGENT, check_quotes, picture_at
from .tool import Tool


def answer(chart, node, label, summary=None, agent="claude"):
    """
    Keep a name.

    Parameters
    ----------
    chart : tool.Map
        The map.
    node : str
        The box's id. That of a picture stands for its first box.
    label : str
        The name.
    summary : str, optional
        What it does.
    agent : str, optional
        Who says so.

    Returns
    -------
    str
        That it is kept.
    """
    if "#" not in node:
        node = {"fn": f"{node}#fn", "lp": f"{node}#head"}.get(node.partition("-")[0], node)
    picture = picture_at(chart.db, node)
    check_quotes(chart, [label, summary or ""], [picture["graph"]["file"]])
    say(chart.db, "labels", node=node, agent=agent, label=label, summary=summary)
    return f"Kept: {node} is called {label}."


TOOL = Tool(
    "post_label",
    "Give a function or a loop on the map a short name in everyday words, and say in a sentence what it does. The name from the"
    " code stays, and yours is marked as Claude's.",
    {
        "node": {"type": "string", "description": "A function or a loop, such as fn-1b2c or lp-3d4e, or a box on its picture."},
        "label": {"type": "string", "pattern": r"^[^\n]{1,40}$", "description": "At most 40 characters: Charge the card."},
        "summary": {"type": "string", "pattern": r"^[^\n]{1,200}$", "description": "At most 200 characters."},
        "agent": AGENT,
    },
    ("node", "label"),
    answer,
    writes=True,
)
