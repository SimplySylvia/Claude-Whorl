"""Turn the map of the newest commit into older ones, as the page does it, from what ``.whorl/history/`` keeps."""

import base64
import json
import zlib


def read_stops(root):
    """
    Read the list of commits.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict
        What ``stops.js`` holds.
    """
    return json.loads((root / ".whorl" / "history" / "stops.js").read_text("utf-8").partition("=")[2].rstrip(";\n"))


def read_change(root, commit):
    """
    Read how to get to a commit from the next newer one.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    commit : str
        Its hash. ``whole`` gives the change from a map with nothing on it to the newest one.

    Returns
    -------
    dict
        The change.
    """
    text = (root / ".whorl" / "history" / f"{commit}.js").read_text("utf-8")
    return json.loads(zlib.decompress(base64.b64decode(text.partition('="')[2].strip('";\n'))))


def apply(taken, change):
    """
    Turn one map into the next.

    Parameters
    ----------
    taken : dict
        A map: ``rest``, ``pictures`` and ``findings`` by id, and ``files``, the lines of each.
    change : dict
        From `read_change`.

    Returns
    -------
    dict
        The next map, in the same form.
    """
    pictures = taken["pictures"] | {picture["graph"]["id"]: picture for picture in change["pictures"]}
    findings = taken["findings"] | {finding["id"]: finding for finding in change["findings"]}
    files = edited(taken["files"], change["files"])
    files = {file: edited(taken["files"].get(file, []), change["lines"].get(file, [])) for file in files}
    return {
        "rest": change["rest"],
        "pictures": {id: pictures[id] for id in edited(taken["pictures"], change["order"])},
        "findings": {id: findings[id] for id in edited(taken["findings"], change["found"])},
        "files": files,
    }


def edited(items, edits):
    """
    Change a list.

    Parameters
    ----------
    items : iterable of str
        The list.
    edits : list of list
        As `changes.edits` gives them.

    Returns
    -------
    list of str
        The other list.
    """
    items = list(items)
    for at, count, new in edits:
        items[at : at + count] = new
    return items
