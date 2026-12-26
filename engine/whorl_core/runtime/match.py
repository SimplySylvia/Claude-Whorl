"""Find the boxes on a map that the things in the traces are."""

import re
from collections import Counter
from typing import NamedTuple

from ..flows.make import flow_ids
from ..system.known import ENGINES
from .calls import query_ways, request_ways

HOLES = re.compile(r":\w+(\{[^/]*\})?\??|\[+(\.\.\.)?\w+\]+|\{\*?\w+\}|\*\w*")
"""How the frameworks write a part of a route that stands for any text."""


class Match(NamedTuple):
    """
    What one thing is on the map.

    Attributes
    ----------
    boxes : dict of str to int
        How often it was done there, by the box's id.
    flow : str or None
        The id of the flow that a request or a job is.
    functions : tuple of str
        The functions that ran for it, without what those call.
    service : str or None
        The box on the first picture: the app that did it, or for a query, a send and a call what it went to.
    """

    boxes: dict
    flow: str = None
    functions: tuple = ()
    service: str = None

    def found(self, thing):
        """
        Tell whether the map has the thing.

        Parameters
        ----------
        thing : things.Thing
            What this is.

        Returns
        -------
        bool
            Whether it has a box. The app that did it isn't enough: that says where it ran, and not what it is.
        """
        return bool(self.boxes or (self.service and thing.kind in ("query", "send", "call")))


class Matcher:
    """
    Finds boxes for things.

    Parameters
    ----------
    entries : list of entries.find.Entry
        Where work enters.
    handed : dict
        What each call hands out, as `entries.handed.handed_out` gives it.
    calls : calls.Calls
        The calls of the repo.
    boxes : boxes.Boxes
        The boxes of the map.
    links : dict of tuple of (things.Thing, things.Thing) to int
        How often the second was done for the first.
    """

    def __init__(self, entries, handed, calls, boxes, links):
        self.calls, self.boxes, self.handed = calls, boxes, handed
        self.flows = dict(zip(entries, flow_ids(entries), strict=True))
        self.by_route, self.above, self.apps = {}, {}, {}
        for entry in entries:
            self.by_route.setdefault((entry.kind, _shape(entry.path)), []).append(entry)
        for (one, other), count in links.items():
            self.above.setdefault(other, Counter())[one] += count
        self.found = {}

    def match(self, things):
        """
        Find the boxes of each thing.

        Parameters
        ----------
        things : dict of things.Thing to int
            The things, and how often each was done.

        Returns
        -------
        dict of things.Thing to Match
            What each is. A thing that is nowhere on the map has no boxes and no service.
        """
        starts = {thing: self._entry(thing) for thing in things if thing.kind in ("request", "job")}
        self._place_services(starts, things)
        for thing, entry in starts.items():
            flow = self.flows[entry] if entry else None
            boxes = dict.fromkeys(self.boxes.of_flow.get(flow, ()), things[thing])
            self.found[thing] = Match(boxes, flow, entry.runs if entry else (), self.apps.get(thing.service))
        for thing in things:
            if thing.kind == "code":
                self._function(thing, things)
        for thing in things:
            if thing.kind in ("query", "send", "call"):
                self.found[thing] = self._reached(thing)
        return self.found

    def _entry(self, thing):
        """
        Find where a request or a job enters.

        Parameters
        ----------
        thing : things.Thing
            The request or the job.

        Returns
        -------
        entries.find.Entry or None
            The one entry that fits, or None.
        """
        kind = "route" if thing.kind == "request" else "queue"
        fits = self.by_route.get((kind, _shape(thing.name)), ()) if thing.name else ()
        for name in (thing.how if kind == "route" else thing.detail, "ANY" if kind == "route" else ""):
            if found := [entry for entry in fits if entry.method == name]:
                return found[0] if len(found) == 1 else None
        return None

    def _place_services(self, starts, things):
        """
        Find the app that each service is, by the routes it answers and the jobs it does.

        Parameters
        ----------
        starts : dict of things.Thing to (entries.find.Entry or None)
            Where each request and job enters.
        things : dict of things.Thing to int
            How often each thing was done.
        """
        votes = {}
        for thing, entry in starts.items():
            if entry and (app := self.boxes.app(entry.file)):
                votes.setdefault(thing.service, Counter())[app] += things[thing]
        self.apps = {service: max(found, key=lambda app: (found[app], app)) for service, found in votes.items()}

    def _function(self, thing, things):
        """
        Find the function that a piece of code is.

        Parameters
        ----------
        thing : things.Thing
            The code.
        things : dict of things.Thing to int
            How often each thing was done.
        """
        near = {self.calls.owners.get(one, one) for above in self.above.get(thing, ()) for one in self._starts(above)}
        near |= {one for level in self.calls.reached(near) for one in level}
        function = self.calls.function(thing.name, thing.file, near)
        boxes = dict.fromkeys(self.boxes.of_function.get(f"fn-{function}", ()), things[thing])
        self.found[thing] = Match(boxes, None, (function,) if function else (), self.apps.get(thing.service))

    def _starts(self, thing, seen=()):
        """
        List the functions to start from, to find what did something for a thing.

        Parameters
        ----------
        thing : things.Thing
            The thing.
        seen : tuple of things.Thing, optional
            What was looked at on the way.

        Returns
        -------
        tuple of str
            Its own functions. For one whose function isn't known, those of what it was done for.
        """
        if thing in seen or thing.kind not in ("request", "job", "code"):
            return ()
        mine = self.found.get(thing)
        if mine and mine.functions:
            return mine.functions
        return tuple(one for above in self.above.get(thing, ()) for one in self._starts(above, (*seen, thing)))

    def _reached(self, thing):
        """
        Find the calls that a query, a send or a request to another service came from.

        Parameters
        ----------
        thing : things.Thing
            The thing.

        Returns
        -------
        Match
            The boxes of those calls, each with how often it was done from there, and the service it went to.
        """
        boxes, functions = {}, []
        for above, count in self.above.get(thing, {}).items():
            starts = self._starts(above)
            call = self._sent(thing, starts) if thing.kind == "send" else self.calls.find(starts, self._ways(thing))
            if call:
                functions.append(call.owner)
                for box in self.boxes.of_step.get(f"fn-{call.owner}", {}).get((call.line, call.label), ()):
                    boxes[box] = boxes.get(box, 0) + count
        return Match(boxes, None, tuple(functions), self._service(thing))

    @staticmethod
    def _ways(thing):
        """
        Say how to tell a call.

        Parameters
        ----------
        thing : things.Thing
            What it did.

        Returns
        -------
        list of collections.abc.Callable
            Tests for `calls.Calls.find`.
        """
        return query_ways(thing) if thing.kind == "query" else request_ways(thing)

    def _sent(self, thing, starts):
        """
        Find the call that put work on a queue.

        Parameters
        ----------
        thing : things.Thing
            The work.
        starts : tuple of str
            The functions to look from.

        Returns
        -------
        calls.Call or None
            The call, or None when none or several could be it.
        """
        fits = {
            (line, name)
            for (_, line, name), handed in self.handed.items()
            for one in handed
            if one.way == "emits" and one.to == thing.name and one.job in ("", thing.detail)
        }
        return self.calls.find(starts, [lambda call: (call.line, call.name) in fits])

    def _service(self, thing):
        """
        Find what a thing went to on the first picture.

        Parameters
        ----------
        thing : things.Thing
            A query, a send or a request to another service.

        Returns
        -------
        str or None
            The id of the box.
        """
        if thing.kind == "query":
            name = ENGINES.get(thing.how, thing.how).lower()
            return self.boxes.service("db", lambda label: label.lower() == name)
        if thing.kind == "send":
            return self.boxes.service("queue", lambda label: label in (thing.name, thing.how) or label.lower() == thing.how)
        parts = thing.name.lower().split(".")
        return self.boxes.service("external", lambda label: label.lower().replace(" ", "") in parts)


def add_apps_asked(found, links):
    """
    Let a request to another app of the repo lead to that app's box.

    Parameters
    ----------
    found : dict of things.Thing to Match
        What each thing is, which is changed.
    links : dict of tuple of (things.Thing, things.Thing) to int
        How often the second was done for the first.
    """
    for one, other in links:
        if one.kind == "call" and other.kind == "request" and one in found and other in found and not found[one].service:
            found[one] = found[one]._replace(service=found[other].service)


def _shape(path):
    """
    Write a route so that it is the same whichever framework wrote it.

    Parameters
    ----------
    path : str
        Such as ``/users/:id`` or ``/users/[id]``. The name of a queue stays as it is.

    Returns
    -------
    str
        For example ``/users/*``.
    """
    return HOLES.sub("*", path).rstrip("/") or path
