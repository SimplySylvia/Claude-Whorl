"""``whorl_context``: what to know before editing a file or a function, in about 300 tokens."""

from ..commands.report import count
from ..store.words import labels_of
from .callers import callers_of
from .findings import is_in, line_of
from .functions import FILE, SYMBOL, find_file, find_function, function, said_not_followed
from .impact import functions_in, reach_back
from .post_label import code_key
from .tool import Tool

MOST = 5
"""How many callers, calls, loops or findings are named. The other tools have them all."""


def answer(chart, file, symbol=None):
    """
    Say what surrounds a function or a file.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file : str
        The file.
    symbol : str, optional
        The function. By default, the whole file.

    Returns
    -------
    str
        What calls it, what it calls, its loops, its open findings and how far a change reaches.
    """
    db = chart.db
    if symbol:
        one = find_function(chart, file, symbol)
        head, file, span = f"{one}, lines {one.first}-{one.last}", one.file, one
        nodes, unsure = _with_inner(db, one.id), said_not_followed(db, one)
    else:
        file = find_file(chart, file)
        nodes, span, unsure = functions_in(db, file), None, []
        head = f"{file}: {count(len(nodes) - 1, 'function')}"
    inside = set(nodes)
    called = [caller for node in nodes for caller in callers_of(db, node) if caller[0].id not in inside]
    away = reach_back(db, nodes)
    marks = ",".join("?" * len(nodes))
    files = len({function(db, node).file for node in away})
    calls = db.execute(
        "SELECT CASE leads WHEN 'package' THEN to_name ELSE name END, min(line) FROM calls"
        f" WHERE caller IN ({marks}) AND leads IN ('function', 'package', 'value') AND coalesce(to_node, '') NOT IN ({marks})"
        " GROUP BY 1 ORDER BY 2",
        [*nodes, *nodes],
    ).fetchall()
    loops = db.execute(f"SELECT kind, first_line, id FROM loops WHERE node IN ({marks}) ORDER BY first_line, id", nodes).fetchall()
    found = [
        one
        for one in chart.findings()
        if one["status"] == "open" and is_in(one, file) and (not span or span.first <= int(one["at"].rpartition(":")[2]) <= span.last)
    ]
    name = labels_of(db).get(f"fn-{span.id}#fn") if span else None
    called_it = "Claude called it, before its code changed" if name and name.key and name.key != code_key(chart, span.id) else "Claude calls it"
    lines = [
        head,
        *([f"{called_it}: {name.label}." + (f" {name.summary}" if name.summary else "")] if name else []),
        _list("Called from", [f"{caller.file}:{line}" + " in a loop" * loop for caller, line, _, loop in called], "nowhere on the map"),
        _list("Calls", [name for name, _ in calls], "nothing outside it"),
        _list("Loops", [f"{kind}" + (f" line {line}" if line else "") + f" lp-{loop}" for kind, line, loop in loops], "none"),
        _list("Open findings", [line_of(one) for one in found], "none", "\n- "),
        f"A change can reach {count(len(away), 'function')} in {count(files, 'file')}.",
        *unsure,
    ]
    return "\n".join(lines)


def _with_inner(db, node):
    """
    List a function and all the ones made in it.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    list of str
        Their ids.
    """
    rows = db.execute(
        "WITH RECURSIVE inner(id) AS (VALUES (?) UNION SELECT n.id FROM nodes n JOIN inner ON n.around = inner.id) SELECT id FROM inner",
        (node,),
    )
    return [one for (one,) in rows]


def _list(title, items, none, between=", "):
    """
    Write a short list.

    Parameters
    ----------
    title : str
        What is listed.
    items : list of str
        The things.
    none : str
        What to say when there are none.
    between : str, optional
        What stands between two of them.

    Returns
    -------
    str
        The title with how many there are, and the first few.
    """
    if not items:
        return f"{title}: {none}"
    items = list(dict.fromkeys(items))
    more = [f"{len(items) - MOST} more"] if len(items) > MOST else []
    first = between if between.startswith("\n") else " "
    return f"{title} ({len(items)}):{first}{between.join([*items[:MOST], *more])}"


TOOL = Tool(
    "whorl_context",
    "Call this before you edit a function or a file. It says in a few lines what calls it, what it calls, its loops, the open"
    " findings there and how far a change can reach.",
    {"file": FILE, "symbol": {**SYMBOL, "description": SYMBOL["description"] + " Leave it out for the whole file."}},
    ("file",),
    answer,
)
