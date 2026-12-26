"""Tell the page what each request and job did when it took the longest, each step with its box."""

from datetime import UTC, datetime


def traces(outlines, matches, titles, services):
    """
    Write the outlines for the page.

    Parameters
    ----------
    outlines : dict of things.Thing to slowest.Outline
        What each request and job did.
    matches : dict of things.Thing to match.Match
        What each thing is on the map.
    titles : dict of str to str
        The title of each picture, by its id.
    services : dict of str to str
        What each box is called, by its id.

    Returns
    -------
    list of dict
        As graph.json's schema has ``traces``, the slowest first. Only those of flows that are on the map, one for each.
    """
    found = {}
    for thing, outline in sorted(outlines.items(), key=lambda one: (one[1].ms, one[0])):
        if thing in matches and matches[thing].flow in titles:
            found[matches[thing].flow] = outline  # the last one is the slowest
    return [
        {
            "id": outline.trace,
            "graph": flow,
            "title": titles[flow],
            "when": f"{datetime.fromtimestamp(outline.start / 1000, UTC):%Y-%m-%d %H:%M} UTC",
            "total_ms": outline.ms,
            "spans": [_step(row, flow, matches, services) for row in outline.rows],
        }
        for flow, outline in reversed(found.items())
    ]


def through(parts, box, shown):
    """
    Choose the trace to show with a box.

    Parameters
    ----------
    parts : collections.abc.Iterable of things.Thing
        What the box stands for.
    box : str
        Its id.
    shown : dict of str to (float, things.Thing, set of things.Thing)
        How long each trace took, the request or job it is of, and all that was done in it, by the id of its flow.

    Returns
    -------
    str or None
        The id of a flow: the one whose picture the box is in, or else the slowest that the box stands for, or else the slowest
        that has one of these things.
    """
    parts = set(parts)
    fits = {flow: (flow == box.partition("#")[0], root in parts, ms) for flow, (ms, root, things) in shown.items() if things & parts}
    return max(fits, key=lambda flow: (fits[flow], flow), default=None)


def _step(row, flow, matches, services):
    """
    Write one row.

    Parameters
    ----------
    row : slowest.Row
        The row.
    flow : str
        The id of the flow whose trace it is.
    matches : dict of things.Thing to match.Match
        What each thing is on the map.
    services : dict of str to str
        What each box is called, by its id.

    Returns
    -------
    dict
        As graph.json's schema has a trace's ``spans``.
    """
    match = matches.get(row.thing)
    here = [flow, match and match.flow]
    boxes = sorted(match.boxes, key=lambda box: (box.partition("#")[0] not in here, not box.startswith("fn-"), box)) if match else []
    place = boxes[0] if boxes else match and match.service
    where = services.get(match.service) if match and row.thing.kind in ("query", "send", "call") else None
    step = {
        "service": where or row.thing.service,
        "name": _name(row.thing),
        "start_ms": row.start_ms,
        "duration_ms": row.ms,
        "error": row.failed > 0,
        "depth": row.depth,
    }
    return step | ({"times": row.times} if row.times > 1 else {}) | ({"node": place} if place else {})


def _name(thing):
    """
    Name a thing in a few words.

    Parameters
    ----------
    thing : things.Thing
        The thing.

    Returns
    -------
    str
        Such as ``GET /api/orders``, ``SELECT items`` or ``mails receipt``.
    """
    words = {"request": (thing.how, thing.name), "call": (thing.how, thing.name), "job": (thing.name, thing.detail)}
    words["send"] = words["job"]
    return " ".join(word for word in words.get(thing.kind, (thing.name,)) if word)
