"""Draw the lists that lead to the flows: web routes by their path, queue workers and timed jobs."""

from ..layout.folders import counted, inside_of, is_folder, shown_from
from ..layout.sheets import Thing, draw_sheets
from ..store.ids import place_id

LISTS = {
    "route": ("routes", "Web routes", "route"),
    "queue": ("workers", "Queue workers", "worker"),
    "timer": ("timers", "Timed jobs", "job"),
}
"""For each kind of entry: the id of its list, its title, and what one of them is called."""

MORE = ("flow", "with the same start")
"""What a box says that leads to the rest of a long list."""


def draw_lists(flows, app=None):
    """
    Draw the lists.

    Parameters
    ----------
    flows : list of tuple of (entries.find.Entry, dict)
        Every entry and its picture.
    app : tuple of (str, str), optional
        For the lists of one of several apps: how their ids start, and the app's name.

    Returns
    -------
    ways_in : list of layout.sheets.Thing
        A box for each list, to put on the front page or on the app's.
    pictures : list of dict
        The lists.
    """
    ways_in, pictures = [], []
    for kind, (name, title, word) in LISTS.items():
        mine = [(entry, picture) for entry, picture in flows if entry.kind == kind]
        if not mine:
            continue
        if app:
            name, title = f"{app[0]}-{name}", f"{title} · {app[1]}" if app[1] else title
        box = {"kind": "flow", "label": title, "sub": counted(len(mine), word), "opens": [name]}
        ways_in.append(Thing(f"\0{name}", 0, box))
        if kind == "route":
            pictures += _by_path(name, title, mine)
        else:
            graph = {"id": name, "title": title, "layer": "L0", "kind": "flows-index"}
            things = [Thing(picture["graph"]["id"], 0, _box(entry, picture)) for entry, picture in mine]
            pictures += draw_sheets(graph, things, {}, more=MORE)
    return ways_in, pictures


def _box(entry, picture, label=None):
    """
    Make the box that opens a flow.

    Parameters
    ----------
    entry : entries.find.Entry
        Where work enters.
    picture : dict
        Its picture.
    label : str, optional
        What the box says. By default, the flow's title.

    Returns
    -------
    dict
        The box, without an id and a place.
    """
    graph, steps = picture["graph"], sum("exit" not in box.get("tags", ()) for box in picture["nodes"]) - 1
    sub = f"{counted(steps, 'step')} · {graph['seed'].rpartition('/')[2]}"
    return {"kind": "flow", "label": label or picture["nodes"][0]["label"], "sub": sub, "opens": [graph["id"]], "file": entry.file}


def _by_path(name, title, flows):
    """
    Draw the web routes as a tree of paths, as folders and files are drawn.

    Parameters
    ----------
    name, title : str
        The id and the title of the first list.
    flows : list of tuple of (entries.find.Entry, dict)
        The routes and their pictures.

    Returns
    -------
    list of dict
        The lists, by path.
    """
    leaves = {}
    for number, (entry, picture) in enumerate(flows):
        parts = [part for part in entry.path.split("/") if part]
        leaves["/".join([*parts, f"{entry.method}\0{number}"])] = entry, picture
    front, shown = shown_from(inside_of(leaves))
    pictures = []
    for folder in sorted(shown):
        graph = {"id": _list_id(name, folder, front), "layer": "L0", "kind": "flows-index"}
        graph["title"] = title if folder == front else f"/{folder.rstrip('/')}"
        things = []
        for path in shown[folder]:
            rest = path.removeprefix(folder).rstrip("/")
            if is_folder(path):
                inside = sum(leaf.startswith(path) for leaf in leaves)
                box = {"kind": "flow", "label": f"/{rest}", "sub": counted(inside, "route"), "opens": [_list_id(name, path, front)]}
            else:
                way, _, last = rest.rpartition("/")
                box = _box(*leaves[path], f"{last.partition(chr(0))[0]} /{way}")
            things.append(Thing(path, 0, box))
        if folder == front and front:
            graph["note"] = f"all start with /{front.rstrip('/')}"
        pictures += draw_sheets(graph, things, {}, more=MORE)
    return pictures


def _list_id(name, folder, front):
    """
    Name the list of the routes that start in the same way.

    Parameters
    ----------
    name : str
        The id of the first list.
    folder : str
        How they start.
    front : str
        How those on the first list start.

    Returns
    -------
    str
        The id.
    """
    return name if folder == front else f"{name}-{place_id(folder)}"
