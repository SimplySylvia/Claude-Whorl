"""Take a map apart into its pictures and files, and find the ones that differ from the last time."""

import hashlib
import json

WHOLE = ("graphs", "nodes", "edges", "loops", "sources")
"""What of graph.json is sent by picture or by file. Everything else in it is small and always sent."""


def compact(value):
    """
    Write a value as JSON with no spaces.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    str
        The JSON.
    """
    return json.dumps(value, separators=(",", ":"))


def pictures_of(graph):
    """
    Put everything about each picture together.

    Parameters
    ----------
    graph : dict
        The parsed graph.json.

    Returns
    -------
    dict of str to dict
        By the picture's id, in the map's order: ``graph``, ``nodes``, ``edges``, and ``loop`` for a picture of a loop.
    """
    found = {picture["id"]: {"graph": picture, "nodes": [], "edges": []} for picture in graph["graphs"]}
    for box in graph["nodes"]:
        found[box["id"].partition("#")[0]]["nodes"].append(box)
    for wire in graph["edges"]:
        found[wire["from"].partition("#")[0]]["edges"].append(wire)
    for loop in graph["loops"]:
        found[loop["id"]]["loop"] = loop
    return found


def rest_of(graph):
    """
    Get what isn't part of any picture or file.

    Parameters
    ----------
    graph : dict
        The parsed graph.json.

    Returns
    -------
    dict
        It, as graph.json has it.
    """
    return {key: value for key, value in graph.items() if key not in WHOLE}


def hashes(parts):
    """
    Name parts by what is in them.

    Parameters
    ----------
    parts : dict
        Anything JSON can hold, by id.

    Returns
    -------
    dict of str to str
        A hash for each.
    """
    return {name: hashlib.sha1(compact(part).encode()).hexdigest() for name, part in parts.items()}


def difference(graph, pictures, before, now):
    """
    Say how a map differs from the last one.

    Parameters
    ----------
    graph : dict
        The parsed graph.json.
    pictures : dict of str to dict
        Its pictures, from `pictures_of`.
    before, now : dict of str to (dict of str to str)
        The hashes of both maps' parts, under ``picture`` and ``source``.

    Returns
    -------
    dict
        ``rest``, from `rest_of`. ``pictures`` and ``sources``, the ones that are new or differ. ``order``, every picture's id,
        and ``files``, every file, for the page to drop what isn't there any more.
    """
    old, new = before["picture"], now["picture"]
    files, was = graph["sources"], before.get("source", {})
    return {
        "rest": rest_of(graph),
        "pictures": [picture for name, picture in pictures.items() if old.get(name) != new[name]],
        "sources": {file: source for file, source in files.items() if was.get(file) != now["source"][file]},
        "order": list(pictures),
        "files": list(files),
    }
