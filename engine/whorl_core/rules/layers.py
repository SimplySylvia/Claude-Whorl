"""Find what tries again on the way to something else that tries again, and how many tries that makes."""

from typing import NamedTuple

from ..entries.find import entries, noted_in
from ..entries.handed import handed_out
from ..entries.texts import Meanings
from .clues import clues
from .tries import OPTIONS

PACKAGES = {
    "exponential-backoff": ("numOfAttempts", 10), "p-retry": ("retries", 10), "async-retry": ("retries", 10),
    "ts-retry-promise": ("retries", 10), "@lifeomic/attempt": ("maxAttempts", 3),
}  # fmt: skip
"""Packages that try what they are handed, with the option that says how often and what it is without one (looked up 2026-12)."""

UNKNOWN = 2
"""How many tries to count where the code doesn't say it here. Trying again means at least two."""

ELSEWHERE = ("on", "once", "setTimeout", "setInterval", "addEventListener", "catch", "process", "nextTick")
"""Calls that run what they are handed at another time, or after an error."""

DEEPEST = 12
"""How many calls lead from one that tries again to the next, at most."""


class Layer(NamedTuple):
    """
    Something that tries again.

    Attributes
    ----------
    kind : str
        ``loop``, ``helper`` for a function or a package that is handed what to try, or ``queue``.
    node : str
        The id of the function it is in. For a queue, of the one that puts the job in.
    file : str
        Its file.
    line : int
        Its line.
    name : str
        What to call it.
    times : int
        How many times it tries in all.
    sure : bool
        Whether the code says so. Else it is the least it can be.
    starts : tuple of str
        The ids of the functions that it tries.
    only : tuple of str
        What it asks about an error before it tries again. Empty when it does after any.
    calls : tuple of int
        The numbers of the calls that it tries, in its own function. For a helper, that of its call.
    """

    kind: str
    node: str
    file: str
    line: int
    name: str
    times: int
    sure: bool
    starts: tuple
    only: tuple = ()
    calls: tuple = ()


class Layers:
    """
    Everything in a repo that tries again.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    noted_as : str
        The rule whose clues hold what `tries.look_at_tries` saw.
    """

    def __init__(self, db, noted_as):
        self.db, self.seen, self.quiet = db, {}, {}
        for clue in clues(db, noted_as):
            if clue.data["is"] == "quiet":
                self.quiet[clue.node] = set(clue.data["calls"])
            else:
                self.seen.setdefault(clue.data["is"], []).append(clue)
        self.at, self.below = {}, {}
        # A loop in a function that is handed what to try belongs to the calls of that function.
        self.helpers = {clue.node: clue for clue in self.seen.get("loop", ()) if clue.data["handed"]}
        for layer in self._loops():
            self.at.setdefault(layer.node, []).append(layer)
            # What stays in the turn of a loop that throws in the end goes on after all.
            self.quiet[layer.node] = self.quiet.get(layer.node, set()) - set(layer.calls)
        for layer in list(self._helped()):
            self.at.setdefault(layer.node, []).append(layer)

    def _loops(self):
        """
        List the loops that try something of their own.

        Yields
        ------
        Layer
            One for each that passes the last error on.
        """
        for clue in self.seen.get("loop", ()):
            if clue.data["throws"] and not clue.data["handed"]:
                calls = tuple(clue.data["calls"])
                starts = self._starts(clue.node, set(calls), always=True)
                said = _said(clue.data.get("times"))
                name = self._name(clue.node)
                yield Layer("loop", clue.node, clue.file, clue.lines[0], name, *said, starts, tuple(clue.data["only"]), calls)

    def _helped(self):
        """
        List the calls that are handed what to try.

        Yields
        ------
        Layer
            One for each.
        """
        for clue in self.seen.get("helper", ()):
            number, said = clue.data["number"], clue.data["said"]
            asked = "SELECT name, leads, to_node, to_name FROM calls WHERE caller = ? AND number = ?"
            row = self.db.execute(asked, (clue.node, number)).fetchone()
            if row is None or number in self.quiet.get(clue.node, ()):
                continue
            (name, leads, target, package), only = row, ()
            if leads == "package" and package in PACKAGES:
                option, usual = PACKAGES[package]
                value = said.get(option, usual)
                times = None if value is None else value + OPTIONS[option]
            elif target in self.helpers:
                loop = self.helpers[target].data
                only = tuple(loop["only"])
                value = said.get(loop["said_by"]) if "said_by" in loop else None
                times = value + loop["more"] if value is not None else None if loop.get("said_by") in said else loop.get("times")
            else:
                continue
            starts = self._handed(clue.node, number)
            if starts and (times is None or times > 1):
                yield Layer("helper", clue.node, clue.file, clue.lines[0], name, *_said(times), starts, only, (number,))

    def _queues(self):
        """
        List the jobs that a queue tries again.

        Yields
        ------
        Layer
            One for each queue, with the most tries that any of its jobs gets.
        """
        if not (self.seen.get("queue") or self.seen.get("job")):
            return
        found = [entry for entry in entries(self.db) if entry.kind == "queue"]
        policies = {(clue.file, clue.data["name"]): clue.data["times"] for clue in self.seen.get("policy", ())}
        meanings, times = Meanings(noted_in(self.db)), {}
        for clue in self.seen.get("queue", ()):
            tries = clue.data["times"] or policies.get(tuple(clue.leads[0][2:]))
            if tries and (name := meanings.fixed(clue.file, *clue.data["name"])):
                for entry in found:
                    if entry.path == name:
                        times.setdefault(entry, []).append((tries, clue))
        work = handed_out(self.db, found)
        for clue in self.seen.get("job", ()):
            tries = clue.data["times"] or policies.get(tuple(clue.leads[0][2:]))
            for one in work.get((clue.file, clue.lines[0], clue.data["call"]), ()) if tries else ():
                for entry in one.picked_up:
                    times.setdefault(entry, []).append((tries, clue))
        for entry, said in times.items():
            most, clue = max(said, key=lambda one: (one[0], one[1].file, -one[1].lines[0]))
            if most > 1:
                yield Layer("queue", clue.node, clue.file, clue.lines[0], entry.path, most, True, entry.runs)

    def stacks(self):
        """
        List every way down from something that tries again to something else that does.

        Returns
        -------
        list of list of tuple of (Layer, list of str)
            As `_stack` gives each.
        """
        if not self.at:
            return []
        layers = [*self._queues(), *(layer for here in self.at.values() for layer in here)]
        return [stack for layer in layers if len(stack := self._stack(layer)) > 1]

    def _stack(self, layer, above=()):
        """
        Find the way down from something that tries again that makes the most tries.

        Parameters
        ----------
        layer : Layer
            Where to start.
        above : tuple of Layer, optional
            Those on the way there.

        Returns
        -------
        list of tuple of (Layer, list of str)
            The layers, from this one down, each with the functions on the way to it.
        """
        if layer in self.below:
            return self.below[layer]
        best = []
        for other, way in self._next(layer):
            # Two that each wait for an error of their own don't add up: what one passes on, the other passes on too.
            apart = layer.only and other.only and not set(layer.only) & set(other.only)
            if other != layer and other not in above and not apart:
                down = self._stack(other, (*above, layer))
                found = [(other, way), *down[1:]]
                best = max(best, found, key=lambda one: tries_of(one))
        result = [(layer, []), *best]
        if not above:
            self.below[layer] = result
        return result

    def _next(self, layer):
        """
        Follow the calls of what is tried, up to the next things that try again.

        Parameters
        ----------
        layer : Layer
            The layer.

        Returns
        -------
        list of tuple of (Layer, list of str)
            Each, with the ids of the functions on a shortest way there.
        """
        waiting, been = [(node, [node]) for node in layer.starts], set(layer.starts)
        found = [(one, []) for one in self.at.get(layer.node, ()) if layer.kind == "loop" and _is_inside(one, layer)]
        while waiting:
            node, way = waiting.pop(0)
            here = [one for one in self.at.get(node, ()) if one != layer]
            found += [(one, way) for one in here]
            if len(way) > DEEPEST:
                continue
            tried = {start for one in here for start in one.starts}
            for start in self._starts(node):
                if start not in been and start not in tried:
                    been.add(start)
                    waiting.append((start, [*way, start]))
        return found

    def _starts(self, node, only=None, always=False):
        """
        List the functions that a function runs and whose errors it passes on.

        Parameters
        ----------
        node : str
            The function's id.
        only : set of int, optional
            The numbers of the calls to look at. By default, all of them.
        always : bool, optional
            Whether to follow calls in a ``try`` too, as those that a loop tries.

        Returns
        -------
        tuple of str
            Their ids.
        """
        quiet, found = set() if always else self.quiet.get(node, set()), []
        asked = "SELECT number, name, to_node FROM calls WHERE caller = ? ORDER BY number"
        for number, name, target in self.db.execute(asked, (node,)).fetchall():
            if number in quiet or (only is not None and number not in only):
                continue
            if target and target not in self.helpers:
                found.append(target)
            if name.rpartition(".")[2] not in ELSEWHERE:
                found += self._handed(node, number)
        return tuple(dict.fromkeys(found))

    def _handed(self, node, number):
        """
        List the functions that are written where a call is given something.

        Parameters
        ----------
        node : str
            The id of the function with the call.
        number : int
            The call's number there.

        Returns
        -------
        tuple of str
            Their ids.
        """
        asked = "SELECT id FROM nodes WHERE around = ? AND handed = ? ORDER BY id"
        return tuple(one for (one,) in self.db.execute(asked, (node, number)))

    def _name(self, node):
        """
        Get the name of a function.

        Parameters
        ----------
        node : str
            Its id.

        Returns
        -------
        str
            The name.
        """
        return self.db.execute("SELECT name FROM nodes WHERE id = ?", (node,)).fetchone()[0]


def _said(times):
    """
    Give the number of tries to count, and whether the code says it.

    Parameters
    ----------
    times : int or None
        What the code says.

    Returns
    -------
    tuple of (int, bool)
        `UNKNOWN` when it says nothing.
    """
    return times or UNKNOWN, times is not None


def _is_inside(layer, loop):
    """
    Tell whether a loop tries another layer of its own function.

    Parameters
    ----------
    layer : Layer
        The other layer.
    loop : Layer
        The loop.

    Returns
    -------
    bool
        Whether the calls of the layer are among those in the loop's ``try``.
    """
    return set(layer.calls) <= set(loop.calls) and (layer.kind == "helper" or len(layer.calls) < len(loop.calls)) and layer != loop


def tries_of(layers):
    """
    Multiply the tries of some layers.

    Parameters
    ----------
    layers : list of tuple of (Layer, list of str)
        The layers.

    Returns
    -------
    int
        The number of tries in all.
    """
    total = 1
    for layer, _ in layers:
        total *= layer.times
    return total
