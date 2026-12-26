"""Add up the numbers of each box and each wire."""

import math

from .steps import through
from .spread import percentile


def metrics(things, matches, boxes, seconds, limits, outlined):
    """
    Add up the numbers of each box.

    Parameters
    ----------
    things : list of kept.Seen
        The things.
    matches : dict of things.Thing to match.Match
        What each is on the map.
    boxes : boxes.Boxes
        The boxes of the map.
    seconds : float
        The time the numbers cover.
    limits : dict of str to float
        How long each flow may take, in milliseconds, by its id. Only those that the team set a budget for.
    outlined : dict of things.Thing to slowest.Outline
        What each request and job did when it took the longest.

    Returns
    -------
    list of dict
        As graph.json's schema has ``metrics``, by the box's id.
    dict of str to float
        How long each flow took, as its ``p95_ms`` has it.
    """
    on, flows, own, under, shows = {}, {}, set(), {}, {}
    for one in things:
        match = matches[one.thing]
        for box, count in match.boxes.items():
            on.setdefault(box, []).append((one, count))
        if match.flow:
            flows.setdefault(match.flow, []).append((one, one.count))
            shows.update(dict.fromkeys(match.boxes, match.flow))
        if match.service and one.thing.kind != "code":
            on.setdefault(match.service, []).append((one, one.count))
            under.setdefault(match.service, set()).update([match.flow] if match.flow else [])
        if one.thing.kind == "code":
            own.update(match.functions)
    for one in things:  # a handler that nothing measured by itself took as long as its request
        match = matches[one.thing]
        if match.flow and len(match.functions) == 1 and match.functions[0] not in own:
            for box in boxes.of_function.get(f"fn-{match.functions[0]}", ()):
                shows[box] = match.flow if box not in on else None  # one that answers two routes has no one budget
                on.setdefault(box, []).append((one, one.count))
    for box, below in boxes.lists(flows).items():
        on[box], under[box] = [part for flow in sorted(below) for part in flows[flow]], below
    took = {flow: _numbers(parts, seconds)["p95_ms"] for flow, parts in flows.items()}
    judged = {box: {"budget_ms": limits[flow]} for box, flow in shows.items() if flow in limits}
    judged |= {box: {"over": worst} for box, below in under.items() if (worst := _worst(below, took, limits))}
    shown = {}
    for thing, outline in outlined.items():
        if thing in matches and (flow := matches[thing].flow) and outline.ms > shown.get(flow, (-1,))[0]:
            shown[flow] = outline.ms, thing, {row.thing for row in outline.rows}
    for box, parts in on.items():
        if flow := through((one.thing for one, _ in parts), box, shown):
            judged.setdefault(box, {})["trace"] = flow
    return [{"node": box, **_numbers(parts, seconds), **judged.get(box, {})} for box, parts in sorted(on.items())], took


def _worst(flows, took, limits):
    """
    Find the flow that is furthest over its budget.

    Parameters
    ----------
    flows : set of str
        The flows to look at.
    took : dict of str to float
        How long each took.
    limits : dict of str to float
        How long each may take.

    Returns
    -------
    dict or None
        As graph.json's schema has ``over``. None when all are within theirs.
    """
    late = [(took[flow] / limits[flow], flow) for flow in flows if took[flow] > limits.get(flow, took[flow])]
    if not late:
        return None
    flow = max(late)[1]
    return {"graph": flow, "p95_ms": took[flow], "budget_ms": limits[flow]}


def _numbers(parts, seconds):
    """
    Put the numbers of several things together.

    Parameters
    ----------
    parts : list of tuple of (kept.Seen, int)
        The things, and how often each was done here. That may be less often than it was done in all.
    seconds : float
        The time the numbers cover.

    Returns
    -------
    dict
        ``p95_ms``, ``calls_per_s`` and ``error_pct``.
    """
    spread, count, failed = {}, 0, 0.0
    for one, times_here in parts:
        share = times_here / one.count
        count, failed = count + times_here, failed + one.failed * share
        for number, times_there in one.spread.items():
            spread[number] = spread.get(number, 0) + times_there * share
    most = min(percentile(spread, 0.95), max(one.slowest_ms for one, _ in parts))
    return {"p95_ms": _short(most), "calls_per_s": _short(count / seconds), "error_pct": round(min(100, 100 * failed / count), 1)}


def edges(graph, matches, ways, seconds):
    """
    Count what went along each wire.

    Parameters
    ----------
    graph : dict
        What graph.json holds.
    matches : dict of things.Thing to match.Match
        What each thing is on the map.
    ways : dict of tuple of (things.Thing, things.Thing) to int
        How often the second was done for the first.
    seconds : float
        The time the numbers cover.

    Returns
    -------
    list of dict
        As graph.json's schema has ``edges``.
    """
    went = {}
    for (one, other), count in ways.items():
        if one not in matches or other not in matches:
            continue
        start, end = matches[one], matches[other]
        pairs = {(a, b) for a in start.boxes for b in end.boxes if a.partition("#")[0] == b.partition("#")[0]}
        if start.service and end.service:
            pairs.add((start.service, end.service))
        for pair in pairs:
            went[pair] = went.get(pair, 0) + count
    drawn = dict.fromkeys((wire["from"], wire["to"]) for wire in graph["edges"])
    return [{"from": a, "to": b, "calls_per_s": _short(went[a, b] / seconds)} for a, b in drawn if (a, b) in went]


def _short(number):
    """
    Round a number to three digits.

    Parameters
    ----------
    number : float
        The number.

    Returns
    -------
    float
        Such as 1230 for 1234 and 0.0123 for 0.01234.
    """
    if not number:
        return 0
    rounded = round(number, 2 - math.floor(math.log10(abs(number))))
    return int(rounded) if rounded == int(rounded) else rounded
