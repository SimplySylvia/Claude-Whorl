"""Draw the files that import each other in a circle."""

from ..layout.contents import module_of
from ..layout.folders import counted
from ..layout.sheets import Thing, draw_sheets
from ..store.ids import circle_id, place_id

LIST = "import-circles"
"""The id of the list of all circles."""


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
    if not found:
        return [], []
    pictures, things = [draw_circle(circle) for circle in found], []
    for circle, picture in zip(found, pictures):
        for box in picture["nodes"]:
            if box["file"] in drawn:
                box["opens"] = [f"file-{place_id(box['file'])}"]
        graph = picture["graph"]
        box = {"kind": "file", "label": _name(circle.way[0].file), "sub": f"{counted(circle.files, 'file')} · {module_of(circle.way[0].file)}"}
        things.append(Thing(graph["id"], 0, {**box, "opens": [graph["id"]]}))
    title = "Import circles"
    graph = {"id": LIST, "title": title, "layer": "L0", "kind": "imports"}
    box = {"kind": "file", "label": title, "sub": counted(len(found), "circle"), "opens": [LIST]}
    return [Thing(f"\0{LIST}", 0, box)], [*draw_sheets(graph, things, {}), *pictures]


def _name(file):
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
    names = [_name(file) for file in files]
    if names[0] == names[1]:
        names = ["/".join(file.split("/")[-2:]) for file in files]
    return f"{names[0]} and {names[1]}" if len(names) == 2 else f"{names[0]}, {names[1]} and {len(names) - 2} more"
