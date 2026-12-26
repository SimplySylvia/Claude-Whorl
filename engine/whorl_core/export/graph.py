"""Put every folder, file, function, loop and line of code of a map into one graph.json."""

import json
from functools import cache

from ..data.draw import draw_data
from ..entries.find import entries
from ..entries.handed import handed_out
from ..flows.lists import draw_lists
from ..flows.make import draw_flows, lead_on
from ..imports.circles import circles
from ..imports.draw import draw_circles, draw_hubs
from ..imports.hubs import hubs
from ..imports.regions import mark_folders
from ..layout.contents import owners
from ..layout.function import draw_function
from ..layout.loop import draw_loop
from ..layout.places import draw_places
from ..machines.picture import draw_machines
from ..platform.draw import draw_platforms
from ..platform.match import place_apps, runs_on
from ..platform.said import read_said
from ..source.commits import is_edited, newest_commit
from ..store.drawings import keep_drawings, kept_drawings
from ..system.draw import apps_in, draw_system, lead_to_tables, put_folders_in
from ..system.places import place_boxes, read_places
from ..system.uses import settings_texts


def build_graph(db, root, places=None, said=None):
    """
    Draw the whole map.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    root : pathlib.Path
        The top of the repo.
    places : dict of str to tuple of (int, int), optional
        Where the boxes of the first picture stand. By default, where the repo's ``.whorl/layout.json`` says.
    said : dict of str to (str or None), optional
        Which app each part of the platform runs. By default, what the repo's ``.whorl/overrides.json`` says.

    Returns
    -------
    dict
        What graph.json holds. The same files always give the same map, in the same order.
    """
    loops = list(_loops(db))
    [revision] = db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
    functions, name = _functions(db, loops, revision), app_name(root)
    drawn = [picture["graph"]["id"].removeprefix("fn-") for picture in functions]
    found = entries(db)
    work = handed_out(db, found)
    flows = draw_flows(db, found, work, owners(db), set(drawn))
    lead_on(functions, flows, work)
    apps = apps_in(db, name)
    platforms = place_apps(settings_texts(db), apps, name, read_said(root) if said is None else said)
    system, app_lists, others = draw_system(db, name, flows, work, apps, runs_on(platforms))
    ways_in, lists = draw_lists(others)
    shown = {picture["graph"]["file"] for picture in functions}
    in_circles, in_middle = circles(db), hubs(db)
    (round_in, rounds), (hub_in, middles) = draw_circles(in_circles, shown), draw_hubs(in_middle, shown)
    rounds += middles
    folders = draw_places(db, name, drawn, [*ways_in, *round_in, *hub_in])
    mark_folders(folders, in_circles, in_middle)
    if system and folders:
        [count] = db.execute("SELECT count(*) FROM files WHERE kind != 'settings'").fetchone()
        put_folders_in(system, folders, count)
    if system:
        place_boxes(system, read_places(root) if places is None else places)
    flows = [picture for _, picture in flows]
    lines_of = cache(lambda file: _lines(root / file))
    data = draw_data(db, settings_texts(db), lines_of, functions)
    if system and data:
        lead_to_tables(system, data[0]["graph"]["id"])
    own = {box["repo"]["path"]: box for box in system["nodes"] if box["kind"] == "service"} if system else {}
    pictures = [
        *([system] if system else []),
        *folders,
        *app_lists,
        *lists,
        *flows,
        *rounds,
        *functions,
        *loops,
        *data,
        *draw_machines(db, functions),
        *draw_platforms(platforms, own),
    ]
    files = sorted(
        {picture["graph"]["file"] for picture in functions}
        | {box["file"] for one in [*rounds, *app_lists] for box in one["nodes"] if "file" in box}
    )
    return {
        "schema_version": 1,
        "graph_rev": revision,
        "app": {"name": name, **_commit(root)},
        "graphs": [picture["graph"] for picture in pictures],
        "nodes": [box for picture in pictures for box in picture["nodes"]],
        "edges": [wire for picture in pictures for wire in picture["edges"]],
        "loops": [picture["loop"] for picture in pictures if "loop" in picture],
        "machines": [],
        "sources": {file: {"start_line": 1, "lines": lines_of(file)} for file in files},
    }


def _commit(root):
    """
    Say which commit a map is of.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict
        ``commit``, and ``edited`` when the files on disk aren't the ones in it. Empty when nothing was ever committed.
    """
    commit = newest_commit(root)
    if not commit:
        return {}
    return {"commit": commit, "edited": True} if is_edited(root) else {"commit": commit}


def app_name(root):
    """
    Name the app a repo holds.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    str
        The name in its package.json, which is the same in every copy of the repo: ``acme`` for ``@acme/root``. Without one,
        and when it is only ``root``, the folder's name.
    """
    try:
        name = json.loads((root / "package.json").read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError, AttributeError):
        name = None
    if not name or not isinstance(name, str) or name == "root":
        return root.name
    return name.removeprefix("@").removesuffix("/root") if name.endswith("/root") else name


def _functions(db, loops, revision):
    """
    Draw every function that has a picture of its own, or that something on another picture leads to.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loops : list of dict
        The pictures of the loops.
    revision : str
        The map's ``graph_rev``.

    Returns
    -------
    list of dict
        The pictures, by file and then by line. The code outside every function has one only when something is in it. A function
        that is only handed to a call is drawn inside the one around it. It has its own picture too when it didn't fit there.
    """
    nodes = db.execute("SELECT id, name FROM nodes ORDER BY file, first_line, name, id").fetchall()
    kept, shown_in, new = kept_drawings(db), owners(db), {}

    def draw(node):
        """
        Take a function's picture from the last time, or draw it.

        Parameters
        ----------
        node : str
            The function's id.

        Returns
        -------
        dict
            The picture.
        """
        if node not in kept:
            kept[node] = new[node] = draw_function(db, node)
        return kept[node]

    drawn = {node: draw(node) for node, _ in nodes if shown_in[node] == node}
    drawn = {node: picture for node, picture in drawn.items() if not _is_empty_file(picture)}
    waiting = [*loops, *drawn.values()]
    while waiting:
        for node in _leads_to(waiting.pop()):
            if node not in drawn:
                drawn[node] = draw(node)
                waiting.append(drawn[node])
    keep_drawings(db, new, revision)
    return [drawn[node] for node, _ in nodes if node in drawn]


def _is_empty_file(picture):
    """
    Tell whether a picture is of a file with no code outside its functions.

    Parameters
    ----------
    picture : dict
        A function's picture.

    Returns
    -------
    bool
        Whether it is.
    """
    return len(picture["nodes"]) == 1 and picture["graph"]["title"] == picture["graph"]["file"].rpartition("/")[2]


def _leads_to(picture):
    """
    List the functions that a picture has a link to.

    Parameters
    ----------
    picture : dict
        A picture.

    Yields
    ------
    str
        A function's id.
    """
    links = [box["same_as"] for box in picture["nodes"] if "same_as" in box]
    for link in [picture["graph"].get("code_of", ""), *links]:
        if link.startswith("fn-"):
            yield link.removeprefix("fn-").partition("#")[0]


def _loops(db):
    """
    Draw every loop.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    dict
        A picture, by file and then by line. Functions that call each other in a circle count as a loop.
    """
    loops = "SELECT l.id FROM loops l JOIN nodes n ON n.id = l.node ORDER BY n.file, coalesce(l.first_line, n.first_line), l.id"
    for (loop,) in db.execute(loops).fetchall():
        yield draw_loop(db, loop)


def _lines(path):
    """
    Read the lines of a file.

    Parameters
    ----------
    path : pathlib.Path
        The file.

    Returns
    -------
    list of str
        Its lines with no line ends, so that they are the same on Windows.
    """
    text = path.read_bytes().decode("utf-8", "replace")
    return [line.removesuffix("\r") for line in text.split("\n")]
