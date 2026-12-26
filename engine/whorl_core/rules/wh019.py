"""WH019: work from a queue that always hands the same work on again."""

from typing import NamedTuple

from ..entries.find import entries, noted_in
from ..entries.handed import handed_out
from ..entries.look import NOTED_AS
from ..entries.texts import Meanings, Texts
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .surely import look_at_surely

LISTS = ("forEach", "map", "flatMap", "filter", "reduce", "some", "every", "find", "sort", "on", "once")
"""Calls that run what they are handed once for each item, or for each event, which may be never."""

FAILS = (".catch",)
"""Calls that run what they are handed only after an error."""

GOES_ON = (".then", ".finally", *FAILS)
"""Calls that run what they are handed after the work before them."""


class Send(NamedTuple):
    """
    A call that hands on work each time some other work is done.

    Attributes
    ----------
    file : str
        Its file.
    line : int
        Its line.
    node : str
        The id of the function it is in.
    name : str
        What it calls.
    to : str
        The queue, the task or the event.
    job : str
        The job's name. Empty when it has none.
    fails : bool
        Whether it is only made after an error.
    """

    file: str
    line: int
    node: str
    name: str
    to: str
    job: str
    fails: bool


def _look(seen):
    """
    Find the calls that no condition decides about.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        What `surely.look_at_surely` notes, and a ``mention`` for each name of a job that another file explains.
    """
    texts = Texts(seen)
    yield from look_at_surely(seen, texts)
    yield from (clue for clue in texts.clues() if clue.data["is"] == "mention")


class _Ways:
    """
    Finds what work leads to.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    work : dict of tuple of (str, int, str) to list of entries.handed.Handed
        What each call hands out.
    """

    def __init__(self, db, work):
        seen = clues(db, "WH019")
        mentions = [clue for clue in seen if "is" in clue.data]
        self.db, self.work, self.led = db, work, {}
        self.meanings = Meanings({**noted_in(db), "mention": mentions})
        self.surely = {clue.node: clue for clue in seen if "calls" in clue.data}

    def leads(self, start):
        """
        List the work that some work leads to each time.

        Parameters
        ----------
        start : tuple of (entries.find.Entry, str)
            What does the work, and the job's name.

        Returns
        -------
        list of tuple of (Send, tuple of (entries.find.Entry, str))
            Each call that hands on work, and what that starts, in the same form.
        """
        if start not in self.led:
            entry, job = start
            self.led[start] = [(send, (other, send.job)) for send, others in self.sends(entry.runs, job) for other in others]
        return self.led[start]

    def sends(self, runs, job):
        """
        List the work that some code hands on whenever it does a job.

        Parameters
        ----------
        runs : tuple of str
            The ids of the functions that do the job.
        job : str
            The job's name.

        Returns
        -------
        list of tuple of (Send, tuple of entries.find.Entry)
            Each call, and what starts with it.
        """
        found, waiting, been = [], [(node, False) for node in runs], set()
        while waiting:
            node, fails = waiting.pop(0)
            if node in been or node not in self.surely:
                continue
            been.add(node)
            clue = self.surely[node]
            rows = self.db.execute("SELECT number, line, name, to_node FROM calls WHERE caller = ?", (node,))
            calls = {number: call for number, *call in rows}
            inside = dict(self.db.execute("SELECT handed, id FROM nodes WHERE around = ? AND handed IS NOT NULL ORDER BY id DESC", (node,)))
            for number, how, kept, jobs in clue.data["calls"]:
                if number not in calls or not all(self._is_for(clue.file, job, *one) for one in jobs):
                    continue
                line, name, target = calls[number]
                late = fails or how == "fails"
                for one in self.work.get((clue.file, line, name), ()):
                    if one.way == "emits" and one.picked_up:
                        found.append((Send(clue.file, line, node, name.removeprefix("?."), one.to, one.job, late), one.picked_up))
                if target:
                    waiting.append((target, late))
                if number in inside and (kept or name.endswith(GOES_ON)) and name.rpartition(".")[2] not in LISTS:
                    waiting.append((inside[number], late or name.endswith(FAILS)))
        return found

    def _is_for(self, file, job, code, sure, same):
        """
        Tell whether code runs for a job.

        Parameters
        ----------
        file : str
            The file of the code.
        job : str
            The job's name.
        code : str
            The name that the code asks for, as `entries.texts.Texts.read` gives it.
        sure : bool
            Whether that is the text itself.
        same : bool
            Whether it runs for that job, or for all others.

        Returns
        -------
        bool
            False also when the name isn't known.
        """
        asked = self.meanings.fixed(file, code, sure)
        return bool(asked and job) and (asked == job) == same


def _hits(db):
    """
    Find work that leads back to itself.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each way round.
    """
    sends = db.execute("SELECT 1 FROM clues WHERE rule = ? AND data LIKE '%\"send\"%' LIMIT 1", (NOTED_AS,))
    if sends.fetchone() is None:
        return
    found = [entry for entry in entries(db) if entry.kind == "queue"]
    if not found:
        return
    work = handed_out(db, found)
    ways = _Ways(db, work)
    starts = {(entry, one.job) for handed in work.values() for one in handed if one.way == "emits" for entry in one.picked_up}
    told = set()
    for start in sorted(starts, key=lambda one: (one[0].file, one[0].line, one[0].path, one[0].method, one[1])):
        way = _round(start, ways)
        if way and frozenset(way) not in told:
            told.add(frozenset(way))
            yield _hit(db, way)


def _round(start, ways):
    """
    Find the shortest way from some work back to itself.

    Parameters
    ----------
    start : tuple of (entries.find.Entry, str)
        What does the work, and the job's name.
    ways : _Ways
        Finds the calls that hand on work.

    Returns
    -------
    list of Send or None
        The calls on the way.
    """
    waiting, been = [(start, [])], {start}
    while waiting:
        here, way = waiting.pop(0)
        for send, other in ways.leads(here):
            if other == start:
                return [*way, send]
            if other not in been:
                been.add(other)
                waiting.append((other, [*way, send]))
    return None


def _hit(db, way):
    """
    Show the way round.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    way : list of Send
        The calls that hand the work on.

    Returns
    -------
    rule.Hit
        The hit, on the picture of the function that hands it on first.
    """
    first, fails = way[0], any(send.fails for send in way)
    picture = function_picture(db, first.node)
    why, marks = [], []
    for step, send in enumerate(way, 1):
        what = f"{send.to} · {send.job}" if send.job not in ("", send.to) else send.to
        when = "Each time the work fails" if send.fails else "Each time"
        starts = "which starts this work again" if step == len(way) else "which starts the next step"
        why.append(f"{when}, {send.name} ({send.file}:{send.line}) hands on {what}, {starts}.")
        marks.append({"file": send.file, "line": send.line, "kind": "cause", "note": f"hands on {what}"})
    marks[0]["step"] = 1  # the only one on the path: the picture shows one function
    why.append("Whorl saw no count, no pause and no condition on the way that could end it.")
    after = "after an error, " if first.fails else ""
    path = [(call_box(picture, first.line)["id"], f"{after}{first.name} hands on {first.to} (L{first.line})")]
    return Hit(picture, path, why, marks, "med" if fails else "high")


RULE = Rule(
    "WH019",
    "Queue or event that feeds itself",
    "high",
    (
        "A function on the way may throw or wait, and so end it or slow it down.",
        "The queue itself may drop work that it already has, or limit how much it takes.",
        "The work may be meant to go on for as long as the program runs.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
