"""Turn a name a person typed into ids on the map."""

LAYERS = {"platform": "platform", "system": "L0", "flow": "L1", "folder": "L0", "file": "L1", "function": "L2", "loop": "L3"}


def find(target, graph, findings):
    """
    Look up what a name means on this map.

    Parameters
    ----------
    target : str
        An id, a layer's name, or any part of the name of a box, picture or finding. Case doesn't matter in a name.
    graph : dict
        The parsed graph.json.
    findings : dict
        The parsed findings.json.

    Returns
    -------
    list of str
        Ids of everything that fits. One id means the name was clear.

    Notes
    -----
    The first of these that finds anything wins: an exact id, a layer (its first picture), an exact name, a part of a
    name.
    """
    named = (
        [(g["id"], g["title"]) for g in graph["graphs"]]
        + [(n["id"], n["label"]) for n in graph["nodes"]]
        + [(f["id"], f"{f['rule']} {f['title']}") for f in findings["findings"]]
    )
    if any(target == id for id, _ in named):
        return [target]
    word = target.casefold()
    if word in LAYERS:
        return [g["id"] for g in graph["graphs"] if g["layer"] == LAYERS[word] and g["kind"] == word][:1]
    exact = [id for id, name in named if name.casefold() == word]
    return exact or [id for id, name in named if word in name.casefold()]
