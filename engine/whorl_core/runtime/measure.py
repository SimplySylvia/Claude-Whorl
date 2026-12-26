"""Put the numbers on the map, for the page to show."""

import json
import math
import os
from datetime import UTC, datetime

from ..entries.find import entries
from ..entries.handed import handed_out
from ..own_folder import make_own_folder
from .boxes import Boxes
from .calls import Calls
from .kept import links, runtime, seen, times
from .match import Matcher, add_apps_asked
from .spread import percentile

HOURS = 24
"""How far back the page's numbers go from the newest span."""

HOUR_MS = 3_600_000
"""An hour, in milliseconds."""

SOURCE = "OpenTelemetry"
"""Where the numbers come from, as the page says it."""


def measure(folder, db, graph):
    """
    Work out what production says about each box, and keep it beside the numbers.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.
    db : sqlite3.Connection
        The repo's map.
    graph : dict
        What graph.json holds.

    Notes
    -----
    It isn't put in graph.json: that file depends on the commit alone, so that the same commit gives the same bytes.
    """
    if not (folder / "runtime" / "numbers.db").exists():
        return
    with runtime(folder) as numbers:
        if not (covered := times(numbers)):
            return
        since = covered[1] // HOUR_MS - HOURS + 1
        things, ways = seen(numbers, since=since), links(numbers, since)
    env = _main_env(things)
    things = [one for one in things if one.thing.env == env]
    seconds = max(1.0, (covered[1] - max(covered[0], since * HOUR_MS)) / 1000)
    found = entries(db)
    boxes = Boxes(graph)
    matcher = Matcher(found, handed_out(db, found), Calls(db, graph["sources"]), boxes, ways)
    matches = matcher.match({one.thing: one.count for one in things})
    add_apps_asked(matches, ways)
    kept = {
        "source": " · ".join([SOURCE, *([f"env:{env}"] if env else [])]),
        "window": _span(seconds),
        "metrics": _metrics(things, matches, boxes, seconds),
        "edges": _edges(graph, matches, ways, seconds),
    }
    on_map = [one for one in things if matches[one.thing].found(one.thing)]
    share = {"on_map": sum(one.count for one in on_map), "of": sum(one.count for one in things)}
    own = make_own_folder(folder) / "runtime"
    half = own / f"measured.{os.getpid()}"
    half.write_text(json.dumps({"graph_rev": graph["graph_rev"], "share": share, "source": _source(covered[1], share), "runtime": kept}), encoding="utf-8")
    half.replace(own / "measured.json")
    _log_unmatched(folder, [one for one in things if one not in on_map])


def share_on_map(folder):
    """
    Say how much of what was read is on the map.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder, after `measure`.

    Returns
    -------
    tuple of (int, int)
        How many times something was done that has a box, and how many times anything was done.
    """
    share = json.loads((folder / "runtime" / "measured.json").read_text(encoding="utf-8"))["share"]
    return share["on_map"], share["of"]


def with_runtime(folder, graph):
    """
    Add what production says to a map, for the page.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder.
    graph : dict
        The parsed graph.json, which is left as it is.

    Returns
    -------
    dict
        The map with its ``runtime``, and where that came from under ``integrations``. The map itself when there are no numbers for just this map.
    """
    try:
        kept = json.loads((folder / "runtime" / "measured.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return graph
    if kept["graph_rev"] != graph["graph_rev"]:
        return graph
    return {**graph, "runtime": kept["runtime"], "integrations": [kept["source"]]}


def _source(newest_ms, share):
    """
    Describe where the numbers came from, for the page's list of sources.

    Parameters
    ----------
    newest_ms : int
        When the newest span began.
    share : dict of str to int
        How much of what was read is on the map.

    Returns
    -------
    dict
        As graph.json's schema has an ``integration``.
    """
    newest = datetime.fromtimestamp(newest_ms / 1000, UTC)
    return {
        "id": "otel",
        "name": SOURCE,
        "what": "Traces from a file",
        "state": "connected",
        "via": "whorl ingest otel <file>",
        "last": f"newest trace {newest:%Y-%m-%d %H:%M} UTC",
        "counts": f"{share['of']:,} spans · {percent(**share)}% on the map",
    }


def percent(on_map, of):
    """
    Say what share of the spans is on the map.

    Parameters
    ----------
    on_map : int
        How many are.
    of : int
        How many there are.

    Returns
    -------
    int
        The percentage, rounded down, so that 100 means all.
    """
    return 100 * on_map // max(of, 1)


def _main_env(things):
    """
    Choose the environment whose numbers count. Those of a test server would only blur them.

    Parameters
    ----------
    things : list of kept.Seen
        Everything there are numbers for.

    Returns
    -------
    str
        The one called production, or else the one with the most requests and jobs. Empty when the traces name none.
    """
    counts = {}
    for one in things:
        counts[one.thing.env] = counts.get(one.thing.env, 0) + (one.count if one.thing.kind in ("request", "job") else 0)
    return max(counts, key=lambda env: (env.lower().startswith("prod"), counts[env], env), default="")


def _metrics(things, matches, boxes, seconds):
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

    Returns
    -------
    list of dict
        As graph.json's schema has ``metrics``, by the box's id.
    """
    on, flows, own = {}, {}, set()
    for one in things:
        match = matches[one.thing]
        for box, count in match.boxes.items():
            on.setdefault(box, []).append((one, count))
        if match.flow:
            flows.setdefault(match.flow, []).append((one, one.count))
        if match.service and one.thing.kind != "code":
            on.setdefault(match.service, []).append((one, one.count))
        if one.thing.kind == "code":
            own.update(match.functions)
    for one in things:  # a handler that nothing measured by itself took as long as its request
        match = matches[one.thing]
        if one.thing.kind in ("request", "job") and len(match.functions) == 1 and match.functions[0] not in own:
            for box in boxes.of_function.get(f"fn-{match.functions[0]}", ()):
                on.setdefault(box, []).append((one, one.count))
    for box, below in boxes.lists(flows).items():
        on[box] = [part for flow in sorted(below) for part in flows[flow]]
    return [{"node": box, **_numbers(parts, seconds)} for box, parts in sorted(on.items())]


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


def _edges(graph, matches, ways, seconds):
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


def _log_unmatched(folder, things):
    """
    Write down what is nowhere on the map, for a person to look at.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.
    things : list of kept.Seen
        The things.
    """
    lines = []
    for count, thing in ((one.count, one.thing) for one in things):
        name = " ".join(part for part in (thing.how, thing.name, thing.detail) if part)
        lines.append(f"{count}\t{thing.service}\t{thing.kind}\t{name}".rstrip())
    text = "What the traces have and the map doesn't: how often, the service, the kind and the name.\n"
    (folder / "ingest.log").write_text(text + "".join(line + "\n" for line in lines), encoding="utf-8")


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


def _span(seconds):
    """
    Write how much time the numbers cover.

    Parameters
    ----------
    seconds : float
        The time.

    Returns
    -------
    str
        For example ``24 h``, ``12 min`` or ``40 s``.
    """
    for size, word in ((3600, "h"), (60, "min")):
        if seconds >= size:
            return f"{round(seconds / size)} {word}"
    return f"{round(seconds)} s"
