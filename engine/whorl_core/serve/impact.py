"""``impact``: everything that leads to a function, near and far."""

from collections import Counter

from ..commands.report import count
from .functions import FILE, SYMBOL, find_file, find_function, function, said_not_followed
from .tool import Tool

MOST = 25
"""How many functions, and how many files, are listed."""


def reach_back(db, nodes):
    """
    Follow the calls to some functions back to where they start.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    nodes : iterable of str
        The functions' ids.

    Returns
    -------
    dict of str to int
        How many calls away each function that leads there is, the nearest first. A function that is handed to a call, as to
        ``map``, runs because of the one around it, so that one counts too. The functions asked about aren't in it.
    """
    start = list(nodes)
    away, waiting = dict.fromkeys(start, 0), start
    while waiting:
        after = []
        for node in waiting:
            rows = db.execute(
                "SELECT caller FROM calls WHERE to_node = ? UNION SELECT around FROM nodes WHERE id = ? AND handed IS NOT NULL",
                (node, node),
            )
            for (caller,) in rows.fetchall():
                if caller not in away:
                    away[caller] = away[node] + 1
                    after.append(caller)
        waiting = after
    return {node: steps for node, steps in away.items() if steps}


def functions_in(db, file):
    """
    List the functions of a file.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    file : str
        The file.

    Returns
    -------
    list of str
        Their ids.
    """
    return [node for (node,) in db.execute("SELECT id FROM nodes WHERE file = ? ORDER BY first_line, name", (file,))]


def answer(chart, file, symbol=None):
    """
    Say what a change to a function, or to a file, can touch.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file : str
        The file.
    symbol : str, optional
        The function. By default, every function in the file.

    Returns
    -------
    str
        The functions that lead there, nearest first, and their files.
    """
    db = chart.db
    if symbol:
        one = find_function(chart, file, symbol)
        name, nodes, unsure = str(one), [one.id], said_not_followed(db, one)
    else:
        name = find_file(chart, file)
        nodes, unsure = functions_in(db, name), []
    away = reach_back(db, nodes)
    if not away:
        return "\n".join([f"{name}: nothing on the map leads here.", *unsure])
    found = [(steps, function(db, node)) for node, steps in away.items()]
    found.sort(key=lambda pair: (pair[0], pair[1].file, pair[1].first))
    files = Counter(other.file for _, other in found)
    size = f"{count(len(found), 'function')} in {count(len(files), 'file')}"
    lines = [f"{name}: {size} lead here. The nearest:"]
    lines += [f"- {count(steps, 'call')} away: {other}" for steps, other in found[:MOST]]
    if len(found) > MOST:
        lines += ["Files with the most of them:"]
        lines += [f"- {other} ({many})" for other, many in sorted(files.items(), key=lambda pair: (-pair[1], pair[0]))[:MOST]]
        lines += [f"- and {len(files) - MOST} more files"] if len(files) > MOST else []
    return "\n".join([*lines, *unsure])


TOOL = Tool(
    "impact",
    "List everything that leads to a function through any number of calls, or to any function of a file: what a change there can"
    " break.",
    {"file": FILE, "symbol": {**SYMBOL, "description": SYMBOL["description"] + " Leave it out for the whole file."}},
    ("file",),
    answer,
)
