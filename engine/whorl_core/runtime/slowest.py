"""Keep the outline of the slowest time that each request and job was done: what it did, when and for how long."""

import re
from typing import NamedTuple

from .things import Thing

MOST_ROWS = 40
"""How many rows an outline has at most."""

TRACE = re.compile(r"[0-9a-f]{32}")
"""How OpenTelemetry writes the id of a trace: at random, so it says nothing about anybody."""


class Row(NamedTuple):
    """
    One thing that was done, once or several times, for the row above it.

    Attributes
    ----------
    thing : things.Thing
        The thing.
    start_ms : float
        When it first began, from the start of the whole.
    ms : float
        How long it was until the last one ended.
    times : int
        How often it was done.
    failed : int
        How often it failed.
    depth : int
        How many rows it is inside of.
    """

    thing: Thing
    start_ms: float
    ms: float
    times: int
    failed: int
    depth: int


class Outline(NamedTuple):
    """
    What a request or a job did.

    Attributes
    ----------
    trace : str
        The id of its trace, to look it up where the traces come from. Empty when it isn't a usual one.
    start : int
        When it began, in milliseconds since 1970.
    ms : float
        How long it took.
    rows : list of Row
        The request itself, and below it what it did, in the order it began.
    """

    trace: str
    start: int
    ms: float
    rows: list


def slowest(spans, first):
    """
    Outline the slowest of each request and job in each hour.

    Parameters
    ----------
    spans : dict of str to total.Done
        Every span of a file, by its id.
    first : int
        The oldest hour that counts.

    Returns
    -------
    dict of tuple of (things.Thing, int) to Outline
        By thing and hour.
    """
    found = {}
    for id, span in spans.items():
        if span.thing is None or span.thing.kind not in ("request", "job") or span.hour < first:
            continue
        key = span.thing, span.hour
        if key not in found or span.ms > spans[found[key]].ms:
            found[key] = id
    below = _below(spans, found.values())
    return {key: _outline(id, spans, below) for key, id in found.items()}


def _below(spans, roots):
    """
    List what is right below each span of some traces.

    Parameters
    ----------
    spans : dict of str to total.Done
        Every span.
    roots : collections.abc.Iterable of str
        The spans whose traces matter. The others are left out, since there can be very many.

    Returns
    -------
    dict of str to list of str
        The ids, by the id of the one they were done for.
    """
    traces, below = {_trace(id) for id in roots}, {}
    for id, span in spans.items():
        if span.parent and _trace(id) in traces:
            below.setdefault(span.parent, []).append(id)
    return below


def _outline(root, spans, below):
    """
    Outline one request or job.

    Parameters
    ----------
    root : str
        The id of its span.
    spans : dict of str to total.Done
        Every span.
    below : dict of str to list of str
        From `_below`.

    Returns
    -------
    Outline
        The outline. What was done several times for the same thing is one row, and a library's own work is passed over. A job that
        was only put on a queue has an outline of its own.
    """
    rows, start, waiting, told = [], spans[root].start, [([root], 0)], set()
    while waiting and len(rows) < MOST_ROWS:
        group, depth = waiting.pop()
        parts = [spans[one] for one in group]
        begins, ends = min(one.start for one in parts), max(one.start + one.ms * 1e6 for one in parts)
        times = (round((begins - start) / 1e6, 3), round((ends - begins) / 1e6, 3))
        rows.append(Row(parts[0].thing, max(0, times[0]), times[1], len(parts), sum(one.failed for one in parts), depth))
        things, looking = {}, list(group)
        while looking:
            for one in below.get(looking.pop(), ()):
                if one in told:  # a file can say anything, also that a span is inside itself
                    continue
                told.add(one)
                if spans[one].thing is None:
                    looking.append(one)
                elif spans[one].thing.kind != "job":
                    things.setdefault(spans[one].thing, []).append(one)
        later = sorted(things.values(), key=lambda ones: (min(spans[one].start for one in ones), spans[ones[0]].thing), reverse=True)
        waiting += [(ones, depth + 1) for ones in later]
    trace = _trace(root)
    return Outline(trace if TRACE.fullmatch(trace) else "", start // 1_000_000, round(spans[root].ms, 3), rows)


def _trace(id):
    """
    Get the trace of a span.

    Parameters
    ----------
    id : str
        The span's id, as `otlp.Span` has it.

    Returns
    -------
    str
        The id of its trace.
    """
    return id.partition("/")[0]
