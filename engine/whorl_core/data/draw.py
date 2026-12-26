"""Draw the tables of a repo, and for each one the functions that use it, which the page shows under Data."""

from ..layout.contents import drawn_in, module_of
from ..layout.folders import counted
from ..layout.sheets import Thing, draw_sheets
from ..layout.words import Ids
from .queries import find_queries
from .tables import read_tables

ROWS = 8
"""How many functions stand in one column."""

MOST_FUNCTIONS = 16
"""How many functions there are on one picture of a table. The others are on the next."""


def draw_data(db, texts, lines_of, functions):
    """
    Draw every table.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    texts : dict of str to str
        What the settings files hold, by path.
    lines_of : collections.abc.Callable
        Gives the lines of a file.
    functions : list of dict
        The pictures of the functions, which the boxes lead to.

    Returns
    -------
    list of dict
        ``graph``, ``nodes`` and ``edges`` of each picture, as graph.json holds them: all tables first, then each table with the
        functions that use it. No picture when the code asks no table for anything and no schema describes one.
    """
    tables = read_tables(texts)
    described = len(tables)
    used = {}
    for query in find_queries(db, tables, lines_of):
        used.setdefault(query.table, []).append(query)
    if not tables:
        return []
    pictures = {picture["graph"]["id"]: picture for picture in functions}
    things, links, below = [], {}, []
    for name, table in tables.items():
        uses = [(query, *_place(db, pictures, query)) for query in used.get(name, ())]
        sheets = _draw_table(name, uses, pictures) if uses else []
        below += sheets
        things.append(Thing(name, 0 if uses else 1, _box(table, uses, sheets)))
        links.update({(name, other): 1 for other in table.refers})
    seed = "the Prisma schema and the queries in the code" if described else "the SQL in the code"
    graph = {"id": "db-map", "title": "Database", "layer": "L0", "kind": "data", "seed": seed}
    return [*draw_sheets(graph, things, links, more=("table", "with fewer links to the others"), wire="refers"), *below]


def _box(table, uses, sheets):
    """
    Describe one table.

    Parameters
    ----------
    table : tables.Table
        The table.
    uses : list of tuple of (queries.Query, str or None, str or None)
        Where the code uses it, with the picture and the box that show each place.
    sheets : list of dict
        Its own pictures.

    Returns
    -------
    dict
        Its box, without an id and a place.
    """
    parts = [counted(len(table.columns), "column")] if table.columns else []
    parts.append(f"{len(uses)} {'query' if len(uses) == 1 else 'queries'}" if uses else "no query found")
    places = []
    for query, _, box in uses:
        place = {"at": f"{query.file}:{query.line}", "does": query.does, "writes": query.writes}
        places.append({**place, "node": box} if box else place)
    about = {"columns": list(table.columns), "indexes": list(table.indexes), "uses": places}
    if table.stored != table.name:
        about["stored"] = table.stored
    box = {"kind": "table", "label": table.name, "sub": " · ".join(parts), "table": about}
    return {**box, "opens": [sheets[0]["graph"]["id"]]} if sheets else box


def _place(db, pictures, query):
    """
    Find what shows a query on the map.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    pictures : dict of str to dict
        The picture of each function, by its id.
    query : queries.Query
        The query.

    Returns
    -------
    tuple of (str or None, str or None)
        The picture of the function, and the box on it that has the line, or else its first box. None twice when the function
        isn't drawn.
    """
    name = f"fn-{drawn_in(db, query.node)}"
    if name not in pictures:
        return None, None
    boxes = pictures[name]["nodes"]
    return name, next((box for box in boxes[1:] if query.line in box.get("lines", ())), boxes[0])["id"]


def _draw_table(name, uses, pictures):
    """
    Draw one table with the functions that use it.

    Parameters
    ----------
    name : str
        The table.
    uses : list of tuple of (queries.Query, str or None, str or None)
        Where the code uses it, by file and line.
    pictures : dict of str to dict
        The picture of each function, by its id.

    Returns
    -------
    list of dict
        The pictures. With too many functions for one, a box opens the next.
    """
    by_function = {}
    for query, picture, _ in uses:
        by_function.setdefault(picture or f"{query.file}#{query.node}", []).append(query)
    # What changes a table comes first: it matters most, and it is seldom much.
    waiting = sorted(by_function.items(), key=lambda one: not any(query.writes for query in one[1]))
    sheets = []
    while waiting:
        number = len(sheets) + 1
        room = len(waiting) if len(waiting) <= MOST_FUNCTIONS else MOST_FUNCTIONS - 1
        shown, waiting = waiting[:room], waiting[room:]
        ident = f"tb-{name}{f'~{number}' if number > 1 else ''}"
        title = f"{name} · {len(shown) + len(waiting)} more functions" if number > 1 else name
        ids = Ids(ident)
        table = {"id": ids.new(name), "kind": "table", "label": name}
        left, right, wires = [], [], []
        for picture, queries in shown:
            box = _function_box(ids, pictures.get(picture), queries)
            wires.append(_wire(box["id"], table["id"], queries))
            (left if wires[-1]["kind"] == "writes" else right).append(box)
        if waiting:
            label = f"{len(waiting)} more"
            opens = [f"tb-{name}~{number + 1}"]
            right.append({"id": ids.new(label), "kind": "table", "label": label, "sub": "functions that use it", "opens": opens})
        _put_beside(table, left, right)
        note = " · ".join([*(["left: what changes it"] if left else []), *(["right: what only reads it"] if right else [])])
        graph = {"id": ident, "title": title, "layer": "L1", "kind": "data", "note": note}
        sheets.append({"graph": graph, "nodes": [*left, table, *right], "edges": wires})
    return sheets


def _put_beside(table, left, right):
    """
    Give the boxes of a table's picture their places: what changes the table before it, and what only reads it after it.

    Parameters
    ----------
    table : dict
        The table's box. Like the others, it gets its ``pos``.
    left, right : list of dict
        The boxes on each side.
    """
    sides = [-(-len(side) // ROWS) for side in (left, right)]
    tallest = max(-(-len(side) // wide) for side, wide in zip((left, right), sides, strict=True) if wide)
    for side, wide, first in ((left, sides[0], 0), (right, sides[1], sides[0] + 1)):
        for at, box in enumerate(side):
            rows = -(-len(side) // wide)
            box["pos"] = {"x": first + at // rows, "y": at % rows + (tallest - rows) // 2}
    table["pos"] = {"x": sides[0], "y": (tallest - 1) // 2}


def _function_box(ids, picture, queries):
    """
    Describe one function that uses a table.

    Parameters
    ----------
    ids : layout.words.Ids
        Makes the id of the box.
    picture : dict or None
        The function's own picture.
    queries : list of queries.Query
        What it asks.

    Returns
    -------
    dict
        The box, without a place.
    """
    file = queries[0].file
    label = picture["nodes"][0]["label"] if picture else file.rpartition("/")[2]
    box = {"id": ids.new(label), "kind": "function", "label": label, "sub": f"{file.rpartition('/')[2]}:{queries[0].line}"}
    box["module"] = module_of(file)
    return {**box, "same_as": picture["nodes"][0]["id"]} if picture else box


def _wire(start, end, queries):
    """
    Join a function to the table.

    Parameters
    ----------
    start, end : str
        The ids of the two boxes.
    queries : list of queries.Query
        What the function asks.

    Returns
    -------
    dict
        The wire. It says what is done, the changes first, and counts as a write when anything is changed.
    """
    words = list(dict.fromkeys(query.does for query in sorted(queries, key=lambda query: not query.writes)))
    label = ", ".join(words[:2]) + (f" +{len(words) - 2}" if len(words) > 2 else "")
    kind = "writes" if any(query.writes for query in queries) else "reads"
    return {"from": start, "to": end, "kind": kind, "source": "static", "label": label, "count": len(queries)}
