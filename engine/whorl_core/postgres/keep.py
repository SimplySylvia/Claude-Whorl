"""Take the values out of what a PostgreSQL server said, and keep the rest in ``.whorl/runtime/``."""

import json
import os
import re

from ..data.queries import tables_in
from ..own_folder import make_own_folder
from ..runtime.clean import clean_query
from .ways import tables_of, way

FILE = "postgres.json"
"""What the answer is kept in, inside of ``.whorl/runtime``."""

MOST_QUERIES = 300
"""How many queries are kept: those that took the most time all in all."""

VALUE = re.compile(r"'(?:[^']|'')*'(?:::[\w. ]+)?|(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
"""A value in what an index is made of."""


def cleaned(said):
    """
    Keep only what holds no value.

    Parameters
    ----------
    said : dict
        The answer, from `ask.ask`.

    Returns
    -------
    dict
        ``version``, ``since``, ``at`` and ``no_queries`` (why there are none, or empty), ``tables`` by schema and name, and
        ``queries``, what took the most time first. Queries that are the same without their values are one.
    """
    # A plan doesn't name the schema. Of two tables called the same, the one in the usual schema counts.
    rows = {table["name"]: table["rows"] for table in sorted(said["tables"], key=lambda table: table["schema"] == "public")}
    queries = {}
    for one in said["queries"]:
        sql = clean_query(one["sql"], "postgresql")
        if sql not in queries:
            touched = tables_of(one["way"]) or [name for name, _, _ in tables_in(sql)]
            queries[sql] = {"sql": sql, "calls": 0, "total_ms": 0.0, "slowest_ms": 0.0, "way": way(one["way"], rows), "tables": touched}
        kept = queries[sql]
        kept["calls"] += one["calls"]
        kept["total_ms"] += one["total_ms"]
        kept["slowest_ms"] = max(kept["slowest_ms"], one["slowest_ms"])
    return {
        "version": said["version"].split()[0],
        "at": said["now"],
        "since": said["since"],
        "no_queries": said["no_queries"],
        "tables": [{**table, "indexes": [_index(index) for index in table["indexes"]]} for table in said["tables"]],
        "queries": sorted(queries.values(), key=lambda one: (-one["total_ms"], one["sql"]))[:MOST_QUERIES],
    }


def _index(index):
    """
    Take the values out of an index.

    Parameters
    ----------
    index : dict
        What the server says about it. An index over ``status = 'paid'`` holds a value.

    Returns
    -------
    dict
        The same with ``?`` for each.
    """
    return {**index, "columns": [VALUE.sub("?", column) for column in index["columns"]]}


def keep(folder, answer):
    """
    Keep an answer in the place of the one before.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.
    answer : dict
        From `cleaned`.
    """
    own = make_own_folder(folder) / "runtime"
    own.mkdir(exist_ok=True)
    (own / ".gitignore").write_text("*\n", encoding="utf-8")
    half = own / f"{FILE}.{os.getpid()}"
    half.write_text(json.dumps(answer), encoding="utf-8")
    half.replace(own / FILE)


def kept(folder):
    """
    Read the answer that was kept.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.

    Returns
    -------
    dict or None
        The answer. None when no server was asked yet.
    """
    try:
        return json.loads((folder / "runtime" / FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
