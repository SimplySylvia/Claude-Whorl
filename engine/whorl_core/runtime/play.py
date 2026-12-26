"""Turn the slowest traces into something the page can play through, one box after the other."""

from .spread import say_time

FURTHEST = 6
"""How many wires the way from one step to the next may have. Beyond that, the token goes straight there."""

REPLY = "Reply"
"""What the box is called that ends a request. An error has a box of its own."""


def playthroughs(graph):
    """
    Write a play-through for each trace.

    Parameters
    ----------
    graph : dict
        The map with its ``runtime``, from `measure.with_runtime`.

    Returns
    -------
    list of dict
        As graph.json's schema has ``playthroughs``, the slowest request or job first.
    """
    runtime, boxes, wires = graph["runtime"], {box["id"]: box for box in graph["nodes"]}, {}
    for wire in graph["edges"]:
        wires.setdefault(wire["from"], []).append(wire["to"])
    late = {one["node"] for one in runtime.get("metrics", ()) if one["p95_ms"] > one.get("budget_ms", one["p95_ms"])}
    found = []
    for trace in runtime.get("traces", ()):
        flow = trace.get("graph")
        steps = _steps(trace, boxes, wires, late) if flow else []
        if len(steps) > 1:
            starts = [flow, *(one for one in boxes[steps[0]["node"]].get("opens", ()) if one.startswith("fn-"))]
            source = f"The slowest time in {runtime['window']}, {trace['when']} · {runtime['source']}"
            found.append({"id": flow, "title": trace["title"], "source": source, "starts_for": starts, "steps": steps})
    return found


def _steps(trace, boxes, wires, late):
    """
    Write the steps of one trace.

    Parameters
    ----------
    trace : dict
        As graph.json's schema has one of ``traces``.
    boxes : dict of str to dict
        The boxes of the map, by their ids.
    wires : dict of str to list of str
        Where the wires of each box lead.
    late : set of str
        The boxes that are over their budget.

    Returns
    -------
    list of dict
        As graph.json's schema has them. Empty when the trace doesn't start at a box of its own flow.
    """
    flow, spans = trace["graph"], [span for span in trace["spans"] if "node" in span]
    if not trace["spans"][0].get("node", "").startswith(f"{flow}#"):
        return []
    entry = boxes[spans[0]["node"]]
    shown = {f"{one}#fn" for one in entry.get("opens", ())}  # the picture of the flow has the steps of this function
    spans = [spans[0], *(span for span in spans[1:] if span["node"] not in shown)]
    slowest = max(spans[1:], key=lambda span: span["duration_ms"], default=None) if entry["id"] in late else None
    steps, last = [], {}
    for span in spans:
        node, picture = span["node"], span["node"].partition("#")[0]
        before = _before(last.get(picture), node, wires)
        steps.append({
            "node": node,
            **({"from": before} if before else {}),
            "at_ms": span["start_ms"],
            "text": _text(span, first=not steps),
            **({"slow": True} if span is slowest else {}),
            **({"error": True} if span["error"] else {}),
        })
        last[picture] = node
    replies = [box for box in boxes.values() if box["id"].startswith(f"{flow}#") and box["label"] == REPLY]
    if len(replies) == 1 and not spans[0]["error"]:
        before = _before(last[flow], replies[0]["id"], wires)
        end = {"node": replies[0]["id"], "at_ms": trace["total_ms"], "text": f"Done after {say_time(trace['total_ms'])}."}
        steps.append(end | ({"from": before} if before else {}))
    return steps


def _text(span, first):
    """
    Say what happens in a step.

    Parameters
    ----------
    span : dict
        A row of the trace.
    first : bool
        Whether it is the request or the job itself.

    Returns
    -------
    str
        One sentence.
    """
    took = say_time(span["duration_ms"])
    if "times" in span:
        fails = ", fails" if span["error"] else ""
        return f"{span['service']}: {span['name']} runs {span['times']:,} times{fails} and takes {took} in all."
    return f"{span['service']}: {span['name']} {'fails after' if span['error'] else 'takes'} {took}{' in all' if first else ''}."


def _before(start, end, wires):
    """
    Find the box that the way to a step comes from.

    Parameters
    ----------
    start : str or None
        The step before it on the same picture.
    end : str
        The step.
    wires : dict of str to list of str
        Where the wires of each box lead.

    Returns
    -------
    str or None
        The last box before it on the shortest way there. The step before it when no wires lead there. None when there is no
        step before it, or when it is the same.
    """
    if start is None or start == end:
        return None
    ways, been = [(start, 0)], {start}
    for here, far in ways:
        if end in wires.get(here, ()):
            return here
        for there in wires.get(here, ()) if far < FURTHEST else ():
            if there not in been:
                been.add(there)
                ways.append((there, far + 1))
    return start
