"""Draw the files that import each other in a circle, and the lists of circles and hubs."""

from ..layout.contents import module_of
from ..layout.folders import counted
from ..layout.sheets import Thing, draw_sheets
from ..store.ids import circle_id, place_id
from .around import draw_hub

LIST = "import-circles"
"""The id of the list of all circles."""

HUBS = "import-hubs"
"""The id of the list of all files in the middle of many others."""


def draw_circle(circle):
    """
    Draw one circle.

    Parameters
    ----------
    circle : circles.Circle
        The circle.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them. The files go to the right and come back in a second row.
    """
    files = [step.file for step in circle.way]
    name, half = f"imports-{circle_id(files)}", (len(files) + 1) // 2
    more = circle.files - len(files)
    graph = {"id": name, "title": _title(files), "layer": "L1", "kind": "imports", "file": files[0]}
    note = "each arrow leads to a file that is imported"
    graph["note"] = f"{note} · {counted(more, 'more file')} can reach these and back" if more else note
    nodes, edges = [], []
    for at, step in enumerate(circle.way):
        place = {"x": at, "y": 0} if at < half else {"x": len(files) - 1 - at, "y": 1}
        label = step.file.rpartition("/")[2]
        box = {"id": f"{name}#{at + 1}", "kind": "file", "label": label, "sub": module_of(step.file), "file": step.file}
        nodes.append({**box, "module": module_of(step.file), "lines": [step.line], "pos": place})
        end = f"{name}#{(at + 1) % len(files) + 1}"
        edges.append({"from": box["id"], "to": end, "kind": "call", "source": "static", "label": f"line {step.line}"})
    return {"graph": graph, "nodes": nodes, "edges": edges}


def draw_circles(found, drawn):
    """
    Draw every circle, and the list that leads to them.

    Parameters
    ----------
    found : list of circles.Circle
        The circles.
    drawn : collections.abc.Container of str
        The files that have a picture of their own.

    Returns
    -------
    ways_in : list of layout.sheets.Thing
        The box for the front page, if there is a circle.
    pictures : list of dict
        The list, and then the circles.
    """
    pictures = [draw_circle(circle) for circle in found]
    about = [(circle.way[0].file, counted(circle.files, "file")) for circle in found]
    return _listed(LIST, "Import circles", "circle", list(zip(about, pictures)), drawn)


def draw_hubs(found, drawn):
    """
    Draw every hub with the files around it, and the list that leads to them.

    Parameters
    ----------
    found : list of hubs.Hub
        The hubs.
    drawn : collections.abc.Container of str
        The files that have a picture of their own.

    Returns
    -------
    ways_in : list of layout.sheets.Thing
        The box for the front page, if there is a hub.
    pictures : list of dict
        The list, and then the hubs.
    """
    pictures = [draw_hub(hub) for hub in found]
    about = [(hub.file, f"{len(hub.before)} need it · it needs {len(hub.after)}") for hub in found]
    return _listed(HUBS, "Files in the middle", "file", list(zip(about, pictures)), drawn)


def _listed(name, title, word, pictures, drawn):
    """
    Draw the list that leads to some pictures.

    Parameters
    ----------
    name, title : str
        The list's id and title.
    word : str
        What one of them is.
    pictures : list of tuple of (tuple of (str, str), dict)
        Each picture, after the file its box is named after and what the box says about it.
    drawn : collections.abc.Container of str
        The files that have a picture of their own.

    Returns
    -------
    ways_in : list of layout.sheets.Thing
        The box for the front page. None when there is nothing to list.
    pictures : list of dict
        The list, and then the pictures, where each file with a picture of its own opens it.
    """
    if not pictures:
        return [], []
    things = []
    for (file, about), picture in pictures:
        for box in picture["nodes"]:
            if box.get("file") in drawn:
                box["opens"] = [f"file-{place_id(box['file'])}"]
        opens = picture["graph"]["id"]
        box = {"kind": "file", "label": file_name(file), "sub": f"{about} · {module_of(file)}", "opens": [opens]}
        things.append(Thing(opens, 0, box))
    box = {"kind": "file", "label": title, "sub": counted(len(pictures), word), "opens": [name]}
    sheets = draw_sheets({"id": name, "title": title, "layer": "L0", "kind": "imports"}, things, {})
    return [Thing(f"\0{name}", 0, box)], [*sheets, *(picture for _, picture in pictures)]


def file_name(file):
    """
    Name a file.

    Parameters
    ----------
    file : str
        Its path.

    Returns
    -------
    str
        Its name. An ``index.ts`` has its folder with it, since there are many.
    """
    name = file.rpartition("/")[2]
    return "/".join(file.split("/")[-2:]) if name.startswith("index.") else name


def _title(files):
    """
    Name a circle by its files.

    Parameters
    ----------
    files : list of str
        The files.

    Returns
    -------
    str
        Such as ``button.tsx and tooltip.tsx``. Two with the same name have their folders with them.
    """
    names = [file_name(file) for file in files]
    if names[0] == names[1]:
        names = ["/".join(file.split("/")[-2:]) for file in files]
    return f"{names[0]} and {names[1]}" if len(names) == 2 else f"{names[0]}, {names[1]} and {len(names) - 2} more"
