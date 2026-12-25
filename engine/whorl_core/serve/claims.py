"""Check what Claude wants to write against the map and the code, so that nothing made up is kept."""

import re

from ..layout.contents import drawn_in
from ..layout.function import draw_function
from ..layout.loop import draw_loop
from .tool import CantAnswer

AGENT = {
    "type": "string",
    "pattern": r"^[a-z][a-z0-9-]{0,39}$",
    "description": "Who says so, such as auditor. claude unless you say otherwise.",
}
"""The schema of an agent's name."""

QUOTE = re.compile(r"`([^`]+)`")
"""Words that are quoted from the code."""


def picture_at(db, node):
    """
    Draw the picture that a box is on.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The box's id.

    Returns
    -------
    dict
        The picture of a function or a loop. A box that isn't on one is refused.
    """
    picture, _, _ = node.partition("#")
    kind, _, name = picture.partition("-")
    table = {"fn": "nodes", "lp": "loops"}.get(kind)
    drawn = None
    if table and db.execute(f"SELECT 1 FROM {table} WHERE id = ?", (name,)).fetchone():
        if kind == "lp":
            drawn = draw_loop(db, name)
        elif drawn_in(db, name) == name:
            drawn = draw_function(db, name)
    if drawn and any(box["id"] == node for box in drawn["nodes"]):
        return drawn
    raise CantAnswer(f"No box on the map is called {node}. Use the ids in square brackets that findings gives for one finding.")


def check_quotes(chart, texts, files):
    """
    Check that everything quoted is in the code.

    Parameters
    ----------
    chart : tool.Map
        The map.
    texts : iterable of str
        What Claude wrote. Words between backticks are a quote.
    files : iterable of str
        The files that may be quoted: those of the boxes it cites.
    """
    files = sorted(set(files))
    code = [(chart.root / file).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n") for file in files]
    for text in texts:
        for quote in QUOTE.findall(text):
            if not any(quote in one for one in code):
                raise CantAnswer(f"`{quote}` isn't in {' or '.join(files)}. Quote the code exactly, as excerpt gives it.")
