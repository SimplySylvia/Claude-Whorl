"""Add the spans of a file up, so that the spans themselves can be forgotten."""

from typing import NamedTuple

from .slowest import slowest
from .spread import group
from .things import thing_of

HOUR = 3_600_000_000_000
"""An hour, in nanoseconds."""

MOST_THINGS = 5000
"""How many different things are told apart. More means that names hold values, and then each would be a thing of its own."""


class Numbers:
    """How often one thing was done in one hour, how long it took and how often it failed."""

    def __init__(self):
        self.count, self.failed, self.total_ms, self.slowest_ms, self.spread = 0, 0, 0.0, 0.0, {}

    def add(self, span):
        """
        Count one time.

        Parameters
        ----------
        span : otlp.Span
            The span.
        """
        self.count += 1
        self.failed += _failed(span)
        self.total_ms += span.ms
        self.slowest_ms = max(self.slowest_ms, span.ms)
        self.spread[group(span.ms)] = self.spread.get(group(span.ms), 0) + 1


class Done(NamedTuple):
    """
    What is remembered of one span until the whole file is read.

    Attributes
    ----------
    thing : things.Thing or None
        What it is about. None for a library's own work.
    parent : str or None
        The id of the span it was done for.
    hour : int
        The hour it began in, since 1970.
    start : int
        When it began, in nanoseconds since 1970.
    ms : float
        How long it took.
    failed : bool
        Whether it failed.
    """

    thing: object
    parent: str
    hour: int
    start: int
    ms: float
    failed: bool


class Totals(NamedTuple):
    """
    What a file adds up to.

    Attributes
    ----------
    numbers : dict of tuple of (things.Thing, int) to Numbers
        By thing and hour.
    links : dict of tuple of (things.Thing, things.Thing, int) to int
        How often the second was done for the first, by hour.
    slowest : dict of tuple of (things.Thing, int) to slowest.Outline
        What each request and job did when it took the longest, by thing and hour.
    first_hour : int
        The oldest hour that counts, since 1970.
    first : int
        When the oldest span that counts began, in nanoseconds since 1970.
    last : int
        When the newest span began, in nanoseconds since 1970.
    spans : int
        How many spans were read.
    inside : int
        How many of them were a library's own work.
    old : int
        How many were from before the first hour.
    crowded : int
        How many were left out because there were too many different things.
    """

    numbers: dict
    links: dict
    slowest: dict
    first_hour: int
    first: int
    last: int
    spans: int
    inside: int
    old: int
    crowded: int


def total(spans, places, hours):
    """
    Add spans up.

    Parameters
    ----------
    spans : collections.abc.Iterable of otlp.Span
        The spans, in any order.
    places : places.Places
        What the repo has.
    hours : int
        How far back to go from the newest span. What the clock says now doesn't matter, so an old file reads the same each time.

    Returns
    -------
    Totals
        What they add up to.
    """
    numbers, things, seen, began = {}, {}, {}, {}
    count = inside = crowded = last = 0
    for span in spans:
        count, last, hour = count + 1, max(last, span.start), span.start // HOUR
        began[hour] = min(began.get(hour, span.start), span.start)
        thing = thing_of(span, places)
        if thing is not None:
            thing = things.setdefault(thing, thing) if thing in things or len(things) < MOST_THINGS else None
            crowded += thing is None
        else:
            inside += 1
        seen[span.id] = Done(thing, span.parent, hour, span.start, span.ms, _failed(span))
        if thing is not None:
            numbers.setdefault((thing, hour), Numbers()).add(span)
    first = (last - hours * HOUR) // HOUR + 1 if count else 0
    since = min((start for hour, start in began.items() if hour >= first), default=0)
    old = sum(there.count for (_, hour), there in numbers.items() if hour < first)
    numbers = {key: there for key, there in numbers.items() if key[1] >= first}
    return Totals(numbers, _links(seen, first), slowest(seen, first), first, since, last, count, inside, old, crowded)


def _links(seen, first):
    """
    Count what was done for what.

    Parameters
    ----------
    seen : dict of str to Done
        Every span, by its id.
    first : int
        The oldest hour that counts.

    Returns
    -------
    dict of tuple of (things.Thing, things.Thing, int) to int
        How often, by hour. A library's own work in between is passed over.
    """
    links = {}
    for thing, parent, hour, *_ in seen.values():
        if thing is None or hour < first:
            continue
        steps = 0
        while parent in seen and seen[parent][0] is None and steps < 100:
            parent, steps = seen[parent][1], steps + 1
        above = seen.get(parent, (None,))[0]
        if above is not None:
            links[above, thing, hour] = links.get((above, thing, hour), 0) + 1
    return links


def _failed(span):
    """
    Tell whether something went wrong.

    Parameters
    ----------
    span : otlp.Span
        The span.

    Returns
    -------
    bool
        Whether it says so, or a request was answered with 500 or more.
    """
    return span.failed or int(_status(span.facts)) >= 500


def _status(facts):
    """
    Get the status a request was answered with.

    Parameters
    ----------
    facts : dict
        A span's attributes.

    Returns
    -------
    int or str
        The status, or 0 when it has none.
    """
    status = facts.get("http.response.status_code", facts.get("http.status_code", 0))
    return status if str(status).isdigit() else 0
