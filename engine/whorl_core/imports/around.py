"""Draw a file in the middle of many others, with those that need it before it and those it needs after it."""

from ..layout.contents import module_of
from ..store.ids import place_id

MOST_BOXES = 6
"""How many boxes there are on each side. The files are put together by folder until they fit."""


def draw_hub(hub):
    """
    Draw one hub.

    Parameters
    ----------
    hub : hubs.Hub
        The hub.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
    """
    name, title = f"imports-{place_id(hub.file)}", hub.file.rpartition("/")[2]
    note = "files are put together by folder · tests aren't counted"
    graph = {"id": name, "title": title, "layer": "L1", "kind": "imports", "file": hub.file, "note": note}
    sides = [_together(side) for side in (hub.before, hub.after)]
    tallest = max(map(len, sides))
    middle = {"id": f"{name}#0", "kind": "file", "label": title, "sub": module_of(hub.file), "file": hub.file}
    middle.update(module=module_of(hub.file), lines=[1], pos={"x": 1, "y": (tallest - 1) // 2})
    nodes, edges = [], []
    for column, boxes in enumerate(sides):
        for row, (folder, files) in enumerate(boxes):
            box = {"id": f"{name}#{len(nodes) + 1}", **_box(folder, files)}
            box["pos"] = {"x": 2 * column, "y": row + (tallest - len(boxes)) // 2}
            nodes.append(box)
            ends = (middle["id"], box["id"]) if column else (box["id"], middle["id"])
            edges.append({"from": ends[0], "to": ends[1], "kind": "call", "source": "static", "count": len(files)})
    return {"graph": graph, "nodes": [middle, *nodes], "edges": edges}


def _box(folder, files):
    """
    Make the box of some files.

    Parameters
    ----------
    folder : str
        Their folder.
    files : list of str
        The files.

    Returns
    -------
    dict
        The box, without an id and a place. A single file has its own name.
    """
    if len(files) > 1:
        parts = folder.rstrip("/").split("/")
        return {"kind": "folder", "label": f"{parts[-1]}/ · {len(files)} files", "sub": f"{'/'.join(parts[:-1]) or '.'}/"}
    [file] = files
    return {"kind": "file", "label": file.rpartition("/")[2], "sub": module_of(file), "file": file, "module": module_of(file)}


def _together(files):
    """
    Put files together by folder until there are few enough boxes.

    Parameters
    ----------
    files : iterable of str
        The files.

    Returns
    -------
    list of tuple of (str, list of str)
        Each folder with its files, the most files first. The fullest folders are taken apart as long as the parts fit.
    """
    groups, whole = {"": sorted(files)}, set()
    while open_ones := groups.keys() - whole:
        folder = min(open_ones, key=lambda one: (-len(groups[one]), one))
        parts = {}
        for file in groups[folder]:
            below = file[len(folder):].partition("/")
            parts.setdefault(folder + below[0] + below[1] if below[1] else f"{folder}./", []).append(file)
        if len(groups) - 1 + len(parts) > MOST_BOXES or parts.keys() == {f"{folder}./"}:
            whole.add(folder)
            continue
        del groups[folder]
        groups.update(parts)
        whole |= {part for part in parts if part.endswith("./")}
    tidy = [(folder.removesuffix("./") or "./", inside) for folder, inside in groups.items()]
    return sorted(tidy, key=lambda one: (-len(one[1]), one[0]))
