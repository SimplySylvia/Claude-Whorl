"""Keep what Claude says about the map, apart from what scripts found."""

import json
import sqlite3
from pathlib import Path
from typing import NamedTuple

TABLES = {
    "triage": ("finding", "agent", "graph_rev", "explanation", "fp_reason", "cites"),
    "labels": ("node", "agent", "graph_rev", "label", "summary", "code_key"),
}
"""The tables and their columns. A later version may only add columns at the end, so that what was said can move to its store."""


class Label(NamedTuple):
    """
    A name that Claude gave.

    Attributes
    ----------
    label : str
        The name.
    summary : str or None
        What it does.
    key : str or None
        What `names.keys` made of the code it was given to.
    """

    label: str
    summary: str | None
    key: str | None


def make_tables(db, kept=None):
    """
    Make the tables, if they aren't there.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    kept : dict of str to list of tuple, optional
        What to put in them, from `read_all`.
    """
    db.executescript((Path(__file__).parent / "words.sql").read_text(encoding="utf-8"))
    for table, rows in (kept or {}).items():
        db.executemany(_insert(table), rows)


def read_all(db):
    """
    Read everything that was said, before a store is thrown away.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, which another version may have made.

    Returns
    -------
    dict of str to list of tuple
        The rows of each table. None for a store that has no such table, or that can't be read.
    """
    kept = {}
    for table, columns in TABLES.items():
        try:
            there = {column for _, column, *_ in db.execute(f"PRAGMA table_info({table})")}
            wanted = (column if column in there else f"NULL AS {column}" for column in columns)
            kept[table] = db.execute(f"SELECT {', '.join(wanted)} FROM {table}").fetchall()
        except sqlite3.DatabaseError:
            continue
    return kept


def _insert(table):
    """
    Write the SQL that puts a row in a table, in the place of an older one.

    Parameters
    ----------
    table : str
        The table.

    Returns
    -------
    str
        The SQL.
    """
    columns = TABLES[table]
    return f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def say(db, table, **values):
    """
    Keep one thing that was said.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    table : str
        ``triage`` or ``labels``.
    **values : str or None
        Each column but ``graph_rev``, which is that of the map as it is now.
    """
    [revision] = db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
    db.execute(_insert(table), [{**values, "graph_rev": revision}[column] for column in TABLES[table]])


def triage_of(db):
    """
    Read what was said about findings.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to dict
        By the finding's id, in the form that findings.json has.
    """
    said = {}
    for finding, *values in db.execute("SELECT finding, agent, graph_rev, explanation, fp_reason, cites FROM triage"):
        one = dict(zip(TABLES["triage"][1:], values, strict=True))
        said[finding] = {name: value for name, value in {**one, "cites": json.loads(one["cites"])}.items() if value is not None}
    return said


def labels_of(db):
    """
    Read what was said about boxes.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to Label
        By the box's id.
    """
    return {node: Label(*said) for node, *said in db.execute("SELECT node, label, summary, code_key FROM labels ORDER BY node")}
