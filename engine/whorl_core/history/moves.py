"""Find the pictures that are of the same code in two maps, though its file or its name is another one."""

import re

from ..page.parts import compact

LINE = re.compile(r":\d+$")
"""The line in the title of a loop's picture."""


def moved(older, newer, renamed):
    """
    Pair the pictures that have another id in the older map.

    Parameters
    ----------
    older, newer : dict of str to dict
        The pictures of both maps, by id.
    renamed : dict of str to str
        The path of each renamed file in the older map, by its path in the newer one.

    Returns
    -------
    dict of str to str
        The id in the older map, by the id in the newer one. Only for pictures that have no other counterpart.
    """
    gone = [picture for id, picture in older.items() if id not in newer]
    come = [picture for id, picture in newer.items() if id not in older]
    pairs = {}
    # First those with the same name in a renamed file, then functions with another name that hold the same.
    for key in (_by_name, _by_content):
        before = _single(key(picture, {}) for picture in gone if picture["graph"]["id"] not in pairs.values())
        after = _single(key(picture, renamed) for picture in come if picture["graph"]["id"] not in pairs)
        pairs |= {after[name]: before[name] for name in after.keys() & before.keys()}
    return dict(sorted(pairs.items()))


def _by_name(picture, renamed):
    """
    Name a picture by its file and its title.

    Parameters
    ----------
    picture : dict
        The picture.
    renamed : dict of str to str
        As `moved` takes it.

    Returns
    -------
    key : tuple or None
        The name. None when it has no file.
    id : str
        The picture's id.
    """
    graph = picture["graph"]
    file = graph.get("file")
    if not file:
        return None, graph["id"]
    before = renamed.get(file, file)
    if graph["kind"] == "file":  # its title may have its folder with it
        return ("file", before, ""), graph["id"]
    title = LINE.sub("", graph["title"]).replace(file, before).replace(file.rpartition("/")[2], before.rpartition("/")[2])
    return (graph["kind"], before, title), graph["id"]


def _by_content(picture, renamed):
    """
    Name the picture of a function by what is on it.

    Parameters
    ----------
    picture : dict
        The picture.
    renamed : dict of str to str
        As `moved` takes it.

    Returns
    -------
    key : tuple or None
        The labels of its boxes without its own name. None for other pictures, and for a function with nothing to tell it by.
    id : str
        The picture's id.
    """
    graph, boxes = picture["graph"], picture["nodes"][1:]
    if graph["kind"] != "function" or len(boxes) < 2:
        return None, graph["id"]
    file = graph["file"]
    return (renamed.get(file, file), compact([box["label"] for box in boxes])), graph["id"]


def _single(named):
    """
    Keep the names that only one picture has.

    Parameters
    ----------
    named : iterable of tuple of (tuple or None, str)
        Names and ids.

    Returns
    -------
    dict of tuple to str
        The id for each name.
    """
    found = {}
    for key, id in named:
        found.setdefault(key, []).append(id)
    return {key: ids[0] for key, ids in found.items() if key is not None and len(ids) == 1}
