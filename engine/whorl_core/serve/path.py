"""``path``: the shortest way from one function to another."""

from .functions import FILE, SYMBOL, find_function, function
from .tool import Tool


def way(db, start, end):
    """
    Find the shortest chain of calls between two functions.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    start, end : str
        Their ids.

    Returns
    -------
    list of tuple of (str, int or None)
        Each function after the first, and the line of the call that leads to it. The line is None for a function that is
        handed to a call in the one before it. Empty when there is no way.
    """
    before, waiting = {start: None}, [start]
    while waiting and end not in before:
        after = []
        for node in waiting:
            rows = db.execute(
                "SELECT to_node, line FROM calls WHERE caller = ? AND to_node IS NOT NULL"
                " UNION ALL SELECT id, NULL FROM nodes WHERE around = ? AND handed IS NOT NULL ORDER BY 2, 1",
                (node, node),
            )
            for other, line in rows.fetchall():
                if other not in before:
                    before[other] = (node, line)
                    after.append(other)
        waiting = after
    steps, node = [], end
    while before.get(node):
        around, line = before[node]
        steps.append((node, line))
        node = around
    return steps[::-1]


def answer(chart, from_file, from_symbol, to_file, to_symbol):
    """
    Say how one function leads to another.

    Parameters
    ----------
    chart : tool.Map
        The map.
    from_file, from_symbol, to_file, to_symbol : str
        The two functions.

    Returns
    -------
    str
        One line for each function on the way.
    """
    start, end = find_function(chart, from_file, from_symbol), find_function(chart, to_file, to_symbol)
    if start.id == end.id:
        return f"Both are {start}."
    steps = way(chart.db, start.id, end.id)
    if not steps:
        back = " The other way round there is one." if way(chart.db, end.id, start.id) else ""
        return f"No chain of calls on the map leads from {start} to {end}.{back} Calls that couldn't be followed may still."
    lines = [f"1. {start}"]
    for number, (node, line) in enumerate(steps, 2):
        lines.append(f"{number}. {function(chart.db, node)} " + (f"(called on line {line})" if line else "(handed to a call there)"))
    return "\n".join(lines)


TOOL = Tool(
    "path",
    "Find the shortest chain of calls from one function to another, with the line of each call.",
    {"from_file": FILE, "from_symbol": SYMBOL, "to_file": FILE, "to_symbol": SYMBOL},
    ("from_file", "from_symbol", "to_file", "to_symbol"),
    answer,
)
