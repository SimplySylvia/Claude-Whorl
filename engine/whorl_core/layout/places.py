"""Draw the way in to a repo: its folders, the files in them, and the functions in a file."""

from collections import Counter

from ..store.ids import place_id
from .contents import module_of, owners
from .folders import draw_folders
from .sheets import Thing, draw_sheets
from .words import function_label, lines_label


def draw_places(db, app, functions, ways_in=()):
    """
    Draw every folder and every file that has a function to show.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    app : str
        The app's name, which is the title of the first picture.
    functions : list of str
        The ids of the functions that have a picture.
    ways_in : iterable of sheets.Thing, optional
        The other boxes on the front page, such as the one that leads to the web routes.

    Returns
    -------
    list of dict
        The pictures, starting with the front page: folders and then files, each by path.
    """
    links = _calls(db)
    facts = "SELECT id, file, name, around, first_line, last_line FROM nodes ORDER BY file, first_line, name, id"
    rows = {row[0]: row for row in db.execute(facts)}
    wanted, files = set(functions), {}
    for node, row in rows.items():
        if node in wanted:
            files.setdefault(row[1], []).append(row)
    within, across = {}, Counter()
    for (start, end), count in links.items():
        one, other = rows[start][1], rows[end][1]
        if one == other:
            within.setdefault(one, {})[start, end] = count
        elif one in files and other in files:
            across[one, other] += count
    quiet = [path for (path,) in db.execute("SELECT path FROM files WHERE kind != 'settings' ORDER BY path") if path not in files]
    pictures = draw_folders(app, {path: len(found) for path, found in files.items()}, quiet, across, ways_in)
    titles = {box["file"]: box["label"] for picture in pictures for box in picture["nodes"] if box["kind"] == "file" and "file" in box}
    for path in sorted(files):
        pictures += _draw_file(path, titles[path], files[path], rows, within.get(path, {}))
    return pictures


def _calls(db):
    """
    Count the calls from one function to another.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    collections.Counter
        How many there are, by the two functions whose pictures show the code. A call to a value, such as a component made
        by ``memo()``, counts as one to the code outside the functions of its file.
    """
    outside = dict(db.execute("SELECT file, id FROM nodes WHERE name = '<file>'"))
    shown_in = owners(db)
    calls = "SELECT caller, to_node, to_file, count(*) FROM calls WHERE leads IN ('function', 'value') GROUP BY 1, 2, 3"
    found = Counter()
    for caller, node, file, count in db.execute(calls):
        target = node or outside.get(file)
        if target and shown_in[caller] != shown_in[target]:
            found[shown_in[caller], shown_in[target]] += count
    return found


def _draw_file(path, title, functions, rows, links):
    """
    Draw the functions of a file.

    Parameters
    ----------
    path : str
        The file.
    title : str
        What the box that opens it says.
    functions : list of tuple
        The ones that have a picture, in code order.
    rows : dict of str to tuple
        Every function, by id.
    links : dict of tuple of (str, str) to int
        How many calls lead from one to another.

    Returns
    -------
    list of dict
        The pictures: one, unless it is a very long file.
    """
    things = []
    for node, _, name, around, first, last in functions:
        box = {"kind": "function", "label": function_label(path, name), "sub": lines_label(first, last), "lines": [first]}
        if name == "<file>":
            box["sub"] = "the code outside every function"
        elif rows[around][2] != "<file>":
            box["sub"] += f" · made in {function_label(path, rows[around][2])}"
        things.append(Thing(node, 0, {**box, "opens": [f"fn-{node}"], "file": path, "module": module_of(path)}))
    graph = {"id": f"file-{place_id(path)}", "title": title, "layer": "L1", "kind": "file", "file": path, "start_line": 1}
    return draw_sheets(graph, things, links)
