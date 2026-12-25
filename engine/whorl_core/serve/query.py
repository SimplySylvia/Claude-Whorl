"""``query``: any question the other tools don't answer, in SQL."""

import sqlite3
import time

from .tool import CantAnswer, Tool

MOST = 100
"""How many rows are given."""

SECONDS = 5
"""How long a question may take."""

ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
"""What a question may do in the store. All of it is reading."""


def answer(chart, sql):
    """
    Answer a question in SQL.

    Parameters
    ----------
    chart : tool.Map
        The map.
    sql : str
        One SELECT.

    Returns
    -------
    str
        The names of the columns and then the rows, with a tab between values.
    """
    db, end = chart.db, time.monotonic() + SECONDS
    db.set_authorizer(lambda what, *_: sqlite3.SQLITE_OK if what in ALLOWED else sqlite3.SQLITE_DENY)
    db.set_progress_handler(lambda: time.monotonic() > end, 10_000)
    try:
        cursor = db.execute(sql)
        rows = cursor.fetchmany(MOST + 1)
    except (sqlite3.Error, sqlite3.Warning) as e:
        late = time.monotonic() > end
        raise CantAnswer(f"It took more than {SECONDS} seconds." if late else f"SQLite says: {e}. Only one SELECT works here.") from e
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None, 0)
    if not cursor.description:
        raise CantAnswer("Only one SELECT works here.")
    lines = ["\t".join(name for name, *_ in cursor.description)]
    lines += ["\t".join("" if value is None else str(value).replace("\n", " ") for value in row) for row in rows[:MOST]]
    if len(rows) > MOST:
        lines.append(f"(more than {MOST} rows; these are the first)")
    return "\n".join(lines)


TOOL = Tool(
    "query",
    "Ask the map anything else with one SQLite SELECT. It is read-only. Tables: files(path, kind, broken);"
    " nodes(id, file, name, async, first_line, last_line, around, loop, handed), one for each function, where around is the"
    " function it is made in and name is like Cart.total or outer/inner; calls(caller, number, name, how, await, loop, line, leads, to_node,"
    " to_file, to_name), where leads is function, value, package, builtin or unresolved; loops(id, kind, node, number, inside,"
    " written, first_line, last_line), where kind is iteration, retry, poll, pagination, recursion or other.",
    {"sql": {"type": "string", "minLength": 1, "description": "SELECT to_name, count(*) FROM calls WHERE leads = 'package' GROUP BY 1"}},
    ("sql",),
    answer,
)
