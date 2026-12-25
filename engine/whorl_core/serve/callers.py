"""``callers``: what calls a function, line by line."""

from ..commands.report import count
from .functions import FILE, SYMBOL, Function, find_function, said_not_followed
from .tool import Tool

MOST = 40
"""How many calls are listed."""


def callers_of(db, node):
    """
    List the calls to a function.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    list of tuple of (functions.Function, int, bool, bool)
        The caller, the line, whether it waits for the answer, and whether the call is in a loop. By file and line.
    """
    rows = db.execute(
        "SELECT n.id, n.file, n.name, n.first_line, n.last_line, c.line, c.await, c.loop FROM calls c JOIN nodes n ON n.id = c.caller"
        " WHERE c.to_node = ? ORDER BY n.file, c.line, c.number",
        (node,),
    )
    return [(Function(*row[:5]), row[5], bool(row[6]), row[7] is not None) for row in rows]


def answer(chart, file, symbol):
    """
    Say what calls a function.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file, symbol : str
        The function.

    Returns
    -------
    str
        One line for each call.
    """
    one = find_function(chart, file, symbol)
    found = callers_of(chart.db, one.id)
    lines = [f"{one}: {count(len(found), 'call')}"]
    for caller, line, waits, loops in found[:MOST]:
        how = ", ".join(["awaited"] * waits + ["in a loop"] * loops)
        lines.append(f"- line {line} in {caller}" + (f" ({how})" if how else ""))
    if len(found) > MOST:
        lines.append(f"- and {len(found) - MOST} more")
    return "\n".join([*lines, *said_not_followed(chart.db, one)])


TOOL = Tool(
    "callers",
    "List every call to a function, with its line, whether it is awaited, and whether it is in a loop. Use it before you change"
    " what a function takes or gives back.",
    {"file": FILE, "symbol": SYMBOL},
    ("file", "symbol"),
    answer,
)
