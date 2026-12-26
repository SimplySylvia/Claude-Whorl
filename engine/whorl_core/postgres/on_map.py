"""Put what a PostgreSQL server said on the tables of the Data view."""

from ..runtime.calls import query_ways
from ..runtime.clean import name_query
from ..runtime.things import Thing

MOST_QUERIES = 15
"""How many queries are shown for one table: those that took the most time all in all."""


def on_map(answer, graph, calls, boxes):
    """
    Find the box of each table and each query.

    Parameters
    ----------
    answer : dict
        From `keep.kept`.
    graph : dict
        What graph.json holds.
    calls : runtime.calls.Calls
        The calls in the code.
    boxes : runtime.boxes.Boxes
        The boxes of the map.

    Returns
    -------
    dict
        ``db_source``, ``db_schema`` and ``db_queries``, as graph.json's schema has them under ``runtime``.
    list of str
        The tables that are nowhere on the map.
    """
    drawn = {}
    for box in graph["nodes"]:
        if "table" in box:
            drawn[box["table"].get("stored", box["label"]).lower()] = box["id"]
    tables, away = {}, []
    for table in sorted(answer["tables"], key=lambda table: table["schema"] != "public"):
        name = table["name"].lower()
        if name in drawn and name not in tables:
            tables[name] = table
        else:
            away.append(f"{table['schema']}.{table['name']}")
    since = f" · since {answer['since'][:10]}" if answer["since"] else ""
    shown = {"db_source": f"PostgreSQL {answer['version']}{since}"}
    shown["db_schema"] = [_schema(drawn[name], table) for name, table in sorted(tables.items())]
    shown["db_queries"], counts, everywhere = [], dict.fromkeys(tables, 0), calls.functions()
    for query in answer["queries"]:
        on = [name for name in dict.fromkeys(map(str.lower, query["tables"])) if counts.get(name, MOST_QUERIES) < MOST_QUERIES]
        place = _place(query["sql"], calls, boxes, everywhere) if on else None
        for name in on:
            counts[name] += 1
            shown["db_queries"].append(_query(drawn[name], place, query))
    return shown, away


def _schema(box, table):
    """
    Describe a table.

    Parameters
    ----------
    box : str
        The id of its box.
    table : dict
        What the server says about it.

    Returns
    -------
    dict
        As graph.json's schema has ``db_schema``.
    """
    columns = [f"{name} {kind}{' or null' if empty else ''}" for name, kind, empty in table["columns"]]
    whole, by_index = table["read_whole"], table["read_by_index"]
    note = f"About {table['rows']:,} rows. Read without an index {_times(whole)}, and with one {_times(by_index)}."
    return {"table": box, "columns": columns, "indexes": [_index(index) for index in table["indexes"]], "note": note}


def _index(index):
    """
    Describe an index.

    Parameters
    ----------
    index : dict
        What the server says about it.

    Returns
    -------
    str
        Such as ``index (owner, made_at) for some rows, used 12 times``.
    """
    how = "" if index["how"] == "btree" else f"{index['how']} "
    some = " for some rows" if index["part"] else ""
    used = f"used {_times(index['used'])}" if index["valid"] else "not usable"
    return f"{how}{index['kind']} ({', '.join(index['columns'])}){some}, {used}"


def _times(count):
    """
    Say how often.

    Parameters
    ----------
    count : int
        The number.

    Returns
    -------
    str
        In words.
    """
    return "never" if not count else "once" if count == 1 else f"{count:,} times"


def _place(sql, calls, boxes, everywhere):
    """
    Find the box of the call that sends a query.

    Parameters
    ----------
    sql : str
        The query, without its values.
    calls : runtime.calls.Calls
        The calls in the code.
    boxes : runtime.boxes.Boxes
        The boxes of the map.
    everywhere : list of str
        The ids of all functions.

    Returns
    -------
    str or None
        The box's id. None when no call fits, or when several do.
    """
    call = calls.find(everywhere, query_ways(Thing("", "", "query", "postgresql", name_query(sql), sql)))
    if not call:
        return None
    found = boxes.of_step.get(f"fn-{call.owner}", {}).get((call.line, call.label), ())
    return min(found, key=lambda box: (not box.startswith("fn-"), box), default=None)


def _query(table, place, query):
    """
    Describe a query on a table.

    Parameters
    ----------
    table : str
        The id of the table's box.
    place : str or None
        That of the call in the code.
    query : dict
        From `keep.cleaned`.

    Returns
    -------
    dict
        As graph.json's schema has ``db_queries``.
    """
    said = {"to": table, "sql": query["sql"], "calls": _times(query["calls"])}
    said |= {"mean_ms": round(query["total_ms"] / query["calls"], 3), "slowest_ms": round(query["slowest_ms"], 3)}
    said |= {"plan": query["way"]} if query["way"] else {}
    return said | ({"from": place} if place else {})
