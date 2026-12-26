"""Put the numbers on the map, for the page to show."""

import json
import os
from datetime import UTC, datetime

from ..entries.find import entries
from ..entries.handed import handed_out
from ..own_folder import make_own_folder
from ..postgres.keep import kept
from ..postgres.on_map import on_map
from .boxes import Boxes
from .budgets import budget_for
from .by_box import edges, metrics
from .calls import Calls
from .kept import links, outlines, runtime, seen, times
from .match import Matcher, add_apps_asked
from .play import playthroughs
from .steps import traces

HOURS = 24
"""How far back the page's numbers go from the newest span."""

HOUR_MS = 3_600_000
"""An hour, in milliseconds."""

SOURCE = "OpenTelemetry"
"""Where the numbers come from, as the page says it."""


def measure(folder, db, graph, budgets):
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
    budgets : list of budgets.Budget
        How long each request and job may take.

    Notes
    -----
    It isn't put in graph.json: that file depends on the commit alone, so that the same commit gives the same bytes.
    """
    said = numbers_for(folder, db, graph, budgets)
    if not said:
        return
    if "unmatched" in said:
        _log_unmatched(folder, said.pop("unmatched"))
    own = make_own_folder(folder) / "runtime"
    half = own / f"measured.{os.getpid()}"
    half.write_text(json.dumps(said), encoding="utf-8")
    half.replace(own / "measured.json")


def numbers_for(folder, db, graph, budgets):
    """
    Work out what production says about each box, and keep nothing.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.
    db : sqlite3.Connection
        The store of the map, which can be an older one.
    graph : dict
        The map.
    budgets : list of budgets.Budget
        How long each request and job may take.

    Returns
    -------
    dict or None
        The ``runtime`` of graph.json's schema, with the ``graph_rev`` it is for, its ``sources``, and what `measured` says about
        it. ``unmatched`` has the things of the traces that are nowhere on the map. None when there are no numbers.
    """
    has_traces, answer = (folder / "runtime" / "numbers.db").exists(), kept(folder)
    if not has_traces and not answer:
        return None
    calls, boxes = Calls(db, graph["sources"]), Boxes(graph)
    shown, about = (_traced(folder, db, graph, budgets, calls, boxes) if has_traces else None) or (None, {})
    sources = [about.pop("source")] if about else []
    if answer:
        tables, about["away"] = on_map(answer, graph, calls, boxes)
        since = f"since {answer['since'][:10]}" if answer["since"] else "all it has"
        shown = {**(shown or {"source": "PostgreSQL", "window": since}), **tables}
        sources.append(_database(answer, tables, about["away"]))
    return {"graph_rev": graph["graph_rev"], **about, "sources": sources, "runtime": shown} if shown else None


def _traced(folder, db, graph, budgets, calls, boxes):
    """
    Work out what the traces say.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder.
    db : sqlite3.Connection
        The repo's map.
    graph : dict
        What graph.json holds.
    budgets : list of budgets.Budget
        How long each request and job may take.
    calls : calls.Calls
        The calls in the code.
    boxes : boxes.Boxes
        The boxes of the map.

    Returns
    -------
    tuple of (dict, dict) or None
        The numbers, as graph.json's schema has ``runtime``, and what `measured` says about them. None when there are none.
    """
    with runtime(folder) as numbers:
        if not (covered := times(numbers)):
            return None
        since = covered[1] // HOUR_MS - HOURS + 1
        things, ways, outlined = seen(numbers, since=since), links(numbers, since), outlines(numbers, since)
    env = _main_env(things)
    things = [one for one in things if one.thing.env == env]
    seconds = max(1.0, (covered[1] - max(covered[0], since * HOUR_MS)) / 1000)
    found = entries(db)
    matcher = Matcher(found, handed_out(db, found), calls, boxes, ways)
    matches = matcher.match({one.thing: one.count for one in things})
    add_apps_asked(matches, ways)
    limits = {flow: ms for entry, flow in matcher.flows.items() if (ms := budget_for(budgets, entry))}
    titles = {picture["id"]: picture["title"] for picture in graph["graphs"]}
    labels = {box["id"]: box["label"] for box in graph["nodes"]}
    steps = traces(outlined, matches, titles, labels)
    numbers_of, took = metrics(things, matches, boxes, seconds, limits, outlined)
    shown = {
        "source": " · ".join([SOURCE, *([f"env:{env}"] if env else [])]),
        "window": _span(seconds),
        "metrics": numbers_of,
        "edges": edges(graph, matches, ways, seconds),
        "traces": steps,
    }
    placed = [one for one in things if matches[one.thing].found(one.thing)]
    share = {"on_map": sum(one.count for one in placed), "of": sum(one.count for one in things)}
    about = {
        "share": share,
        "missed": _missed(titles, took, limits),
        "unused": [one.name for one in budgets if not any(one.fits(entry) for entry in found)],
        "source": _source(covered[1], share),
        "unmatched": [one for one in things if one not in placed],
    }
    return shown, about


def _database(answer, tables, away):
    """
    Describe the database, for the page's list of sources.

    Parameters
    ----------
    answer : dict
        What the server said, from `postgres.keep.kept`.
    tables : dict
        What of it is shown, from `postgres.on_map.on_map`.
    away : list of str
        The tables that aren't on the map.

    Returns
    -------
    dict
        As graph.json's schema has an ``integration``.
    """
    shown = len(tables["db_schema"])
    return {
        "id": "postgres",
        "name": "PostgreSQL",
        "what": "Tables, indexes and query times",
        "state": "connected",
        "via": "whorl ingest postgres",
        "last": f"asked {answer['at'][:16].replace('T', ' ')} UTC",
        "counts": f"{shown} of {shown + len(away)} tables on the map · {len(answer['queries'])} queries",
    }


def measured(folder):
    """
    Read what `measure` found out.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder, after `measure`.

    Returns
    -------
    dict
        ``share``, how many times something was done that has a box (``on_map``) and how many times anything was (``of``).
        ``missed``, the requests and jobs over their budget, the worst first: each a list of its name, how long it took and how long
        it may take, in milliseconds. ``unused``, the budgets that are for nothing in the code. ``away``, the tables of the database
        that aren't on the map. Without traces, only the last is there, and without a database it isn't.
    """
    return json.loads((folder / "runtime" / "measured.json").read_text(encoding="utf-8"))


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
        The map with its ``runtime``, where that came from under ``integrations``, and its traces as ``playthroughs``. The map
        itself when there are no numbers for just this map.
    """
    try:
        said = measured(folder)
    except (OSError, ValueError):
        return graph
    if said["graph_rev"] != graph["graph_rev"]:
        return graph
    shown = {**graph, "runtime": said["runtime"], "integrations": said["sources"]}
    plays = playthroughs(shown)
    return {**shown, "playthroughs": plays} if plays else shown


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


def _missed(titles, took, limits):
    """
    List the requests and jobs that take longer than they may.

    Parameters
    ----------
    titles : dict of str to str
        The title of each picture, by its id.
    took : dict of str to float
        How long each flow took, by its id.
    limits : dict of str to float
        How long each may take.

    Returns
    -------
    list of tuple of (str, float, float)
        The name of each, how long it took and how long it may take. The worst first.
    """
    late = sorted((-ms / limits[flow], flow) for flow, ms in took.items() if ms > limits.get(flow, ms))
    return [(titles[flow], took[flow], limits[flow]) for _, flow in late]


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
