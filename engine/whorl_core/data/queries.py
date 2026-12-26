"""Find the calls that ask a table for something, or change what is in it."""

import json
import re
from typing import NamedTuple

from ..entries.find import TESTS
from .tables import Table

LOOKS = re.compile(r"(find(Many|First|Unique)(OrThrow)?|count|aggregate|groupBy)")
"""The methods of a Prisma model that only look."""

CHANGES = re.compile(r"(create|update|delete)(Many(AndReturn)?)?|upsert")
"""Those that change what is kept."""

ASKS = re.compile(r"(^|\.)(\w*[qQ]uery\w*|execute\w*|\$?(query|execute)Raw(Unsafe)?|raw|prepare|exec|unsafe)$")
"""How a call is named that may be handed SQL."""

SQL = re.compile(
    r"(?:^|[\"'`(])\s*(?:--[^\n]*\n\s*)*(?=select\b.*?\bfrom\b|insert\s+into\b|update\s[^;]*?\sset\b|delete\s+from\b|with\s.*?\bas\b)"
    r"(\w+)(.*)",
    re.I | re.S,
)
"""Where SQL starts in the code of a call. A sentence that starts with "Update" is none."""

NAMES = re.compile(r"\b(from|join|into|update)\s+(?:only\s+)?[\"`]?(?:(\w+)[\"`]?\.[\"`]?)?([A-Za-z_]\w*)\b[\"`]?(?!\s*[(.])", re.I)
"""A table in SQL, with the word before it and its schema."""

OWN = re.compile(r"(system|information_schema|pg_\w+)$", re.I)
"""The schemas where a database keeps what it knows about itself."""

MADE = re.compile(r"\b(\w+)\s+as\s+(?:not\s+)?(?:materialized\s*)?\(", re.I)
"""A name that a query gives to a part of itself."""

NO_TABLES = {"select", "set", "lateral", "unnest", "values", "only", "dual", "of", "skip", "nowait", "where", "now", "the", "a"}
"""Words that come after those of `NAMES` and are no table."""

LONGEST = 80
"""How many lines of one call are read."""


class Query(NamedTuple):
    """
    One place in the code that uses a table.

    Attributes
    ----------
    table : str
        The name of the table.
    node : str
        The id of the function it is in.
    file : str
        Its file.
    line : int
        Its line.
    does : str
        ``findMany``, or the first word of the SQL.
    writes : bool
        Whether it changes what is kept.
    """

    table: str
    node: str
    file: str
    line: int
    does: str
    writes: bool


def find_queries(db, tables, lines_of):
    """
    Find every place in the code that uses a table.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    tables : dict of str to tables.Table
        The tables that a schema describes. Those that only SQL names are added.
    lines_of : collections.abc.Callable
        Gives the lines of a file.

    Returns
    -------
    list of Query
        By file and line. Tests aren't looked at.
    """
    known = {name[:1].lower() + name[1:]: name for name in tables}
    stored = {table.stored.lower(): name for name, table in tables.items()} | {name.lower(): name for name in tables}
    found, made = [], {}
    names = [name for (name,) in db.execute("SELECT DISTINCT name FROM calls") if _on_model(name, known) or ASKS.search(name)]
    rows = db.execute(
        "SELECT caller, file, c.name, line FROM calls c JOIN nodes n ON n.id = c.caller"
        " WHERE c.name IN (SELECT value FROM json_each(?)) ORDER BY file, line, number, caller",
        (json.dumps(names),),
    )
    for node, file, name, line in rows.fetchall():
        if TESTS.search(file):
            continue
        parts = name.replace("?.", ".").split(".")
        if _on_model(name, known):
            found.append(Query(known[parts[-2]], node, file, line, parts[-1], bool(CHANGES.fullmatch(parts[-1]))))
        else:
            lines = lines_of(file)
            if file not in made:  # SQL is often put together from parts that are written elsewhere in the file
                made[file] = {one.lower() for one in MADE.findall("\n".join(lines))} | NO_TABLES
            for table, does, writes in _in_sql(lines[line - 1 : line - 1 + LONGEST], parts[-1], made[file]):
                if table.lower() not in stored:
                    stored[table.lower()] = table
                    tables[table] = Table(table, table)
                found.append(Query(stored[table.lower()], node, file, line, does, writes))
    return found


def _on_model(name, known):
    """
    Tell whether a call is a query on a Prisma model.

    Parameters
    ----------
    name : str
        What is called, such as ``prisma.user.findMany``.
    known : dict of str to str
        The models, by what the client calls them.

    Returns
    -------
    bool
        Whether it is.
    """
    parts = name.replace("?.", ".").split(".")
    return len(parts) > 1 and parts[-2] in known and bool(LOOKS.fullmatch(parts[-1]) or CHANGES.fullmatch(parts[-1]))


def _in_sql(lines, name, made):
    """
    Find the tables in the SQL that a call is handed.

    Parameters
    ----------
    lines : list of str
        The code from the line of the call on.
    name : str
        The last part of what it calls.
    made : set of str
        Words that are no table in this file, in lower case.

    Returns
    -------
    list of tuple of (str, str, bool)
        Each table, what is done with it, and whether that changes it. Empty when there is no SQL.
    """
    return tables_in(_call("\n".join(lines), name), made)


def tables_in(code, made=frozenset(NO_TABLES)):
    """
    Find the tables in some SQL.

    Parameters
    ----------
    code : str
        The SQL, or a call that has some.
    made : collections.abc.Set of str, optional
        Words that are no table, in lower case.

    Returns
    -------
    list of tuple of (str, str, bool)
        As `_in_sql` has them.
    """
    sql = SQL.search(code)
    if not sql:
        return []
    made = made | {one.lower() for one in MADE.findall(code)}
    does, text = sql[1].upper(), sql[1] + re.sub(r"--[^\n]*|\bextract\s*\([^)]*\)", "", sql[2], flags=re.I)
    found = {}
    for word, schema, table in NAMES.findall(text):
        if table.lower() not in made and not OWN.match(schema) and not table.lower().startswith("pg_"):
            changed = word.lower() in ("into", "update") or (does == "DELETE" and not found)
            found[table] = found.get(table, False) or changed
    return [(table, does if changed else "SELECT", changed) for table, changed in found.items()]


def _call(code, name):
    """
    Cut one call out of the code.

    Parameters
    ----------
    code : str
        Code that has the call in its first line.
    name : str
        The last part of what it calls.

    Returns
    -------
    str
        From its bracket, or the start of its template, to where that ends. Brackets inside of texts count too, which only matters
        for SQL with an odd one.
    """
    start = re.search(rf"{re.escape(name)}\s*(?:<[^(`]*>)?\s*([(`])", code)
    if not start:
        return ""
    opened = start.start(1)
    if code[opened] == "`":
        return code[opened : code.find("`", opened + 1) + 1 or None]
    depth = 0
    for at in range(opened, len(code)):
        depth += {"(": 1, ")": -1}.get(code[at], 0)
        if not depth:
            return code[opened : at + 1]
    return code[opened:]
