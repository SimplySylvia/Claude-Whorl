"""List where work enters an app, from what was noted in its files."""

import re
from typing import NamedTuple

from ..rules.clues import clues
from .exports import METHODS, next_path
from .look import NOTED_AS
from .mounts import Mounts
from .nest import Apps
from .paths import joined
from .texts import Meanings
from .workers import Jobs

TESTS = re.compile(
    r"(^|/)(__tests__|__mocks__|tests?|e2e|cypress|playwright)/|[.-](test|spec|stories|fixture)\."
    r"|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$"
)
"""Files that only run while the app is tested."""

KINDS = ("route", "queue", "timer")

DEEPEST = 10
"""How many variables one is followed through. Only those that go round in a circle need more."""


class Entry(NamedTuple):
    """
    One place where work enters.

    Attributes
    ----------
    kind : str
        ``route`` for a web address, ``queue`` for what a queue or an event starts, ``timer`` for what runs at set times.
    method : str
        A route's web method. ``ANY`` when one function answers them all. For the others the job's own name, often empty.
    path : str
        The web path, as the framework writes it. For the others the queue, the event or the schedule, as the code has it.
    file : str
        The file that sets it up.
    line : int
        The line there.
    node : str
        The id of the function that sets it up, which is mostly the code outside every function.
    runs : tuple of str
        The ids of the functions that handle it. Empty when Whorl can't tell.
    before : tuple of str
        The ids of the functions that run before those.
    named : bool
        Whether the queue or the event has the same name each time the code runs.
    """

    kind: str
    method: str
    path: str
    file: str
    line: int
    node: str
    runs: tuple
    before: tuple = ()
    named: bool = True


def noted_in(db):
    """
    Get what was noted in every file but those of tests.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to list of rules.clues.Kept
        By what it is.
    """
    noted = {}
    for clue in clues(db, NOTED_AS):
        if not TESTS.search(clue.file):
            noted.setdefault(clue.data["is"], []).append(clue)
    return noted


def entries(db):
    """
    List every place where work enters the app.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of Entry
        Routes first, by path and method. One that is set up twice, such as a router put in two places, is there for each path.
    """
    noted = noted_in(db)
    values = {(clue.file, clue.data["variable"]): clue.leads for clue in noted.get("value", ())}
    found = {*_exported(db, noted.get("export", ()), values), *_routed(noted, values), *_answered(noted), *_viewed(noted), *_started(noted, values)}
    return sorted(found, key=lambda entry: (KINDS.index(entry.kind), entry.path, entry.method, entry.file, entry.line))


def _functions(leads, values, depth=0):
    """
    Follow names to the functions they run.

    Parameters
    ----------
    leads : list of list
        Where each name leads: the kind, the function's id, the file and the name there.
    values : dict of tuple of (str, str) to list of list
        Where the names lead that a variable is made of, by its file and name.
    depth : int, optional
        How many variables led here.

    Returns
    -------
    tuple of str
        Their ids, each once.
    """
    found = []
    for kind, node, file, name in leads:
        if kind == "function":
            found.append(node)
        elif kind == "value" and depth < DEEPEST:
            found += _functions(values.get((file, name), ()), values, depth + 1)
    return tuple(dict.fromkeys(found))


def _exported(db, noted, values):
    """
    List the routes of Next.js.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    noted : list of rules.clues.Kept
        The exports with a name that Next.js looks for.
    values : dict
        As in `_functions`.

    Yields
    ------
    Entry
        A route each.
    """
    settings = db.execute("SELECT path FROM files WHERE kind = 'settings'").fetchall()
    packages = {path.rpartition("/")[0] for (path,) in settings if path.rpartition("/")[2] == "package.json"}
    for clue in noted:
        path, by_method = next_path(clue.file, packages)
        name = clue.data["as"]
        if path and by_method and name == "*":
            for method, lead in zip(METHODS, clue.leads, strict=True):
                if lead[0] in ("function", "value"):
                    yield Entry("route", method, path, clue.file, clue.lines[0], clue.node, _functions([lead], values))
            continue
        if path is None or by_method == (name == "default"):
            continue
        method = name if by_method else clue.data.get("method", "ANY")
        yield Entry("route", method, path, clue.file, clue.lines[0], clue.node, _functions(clue.leads, values))


def _routed(noted, values):
    """
    List the routes on routers, with the paths those are put at.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.
    values : dict
        As in `_functions`.

    Yields
    ------
    Entry
        A route each, once for each full path.
    """
    mounts = Mounts(noted)
    for clue in noted.get("route", ()):
        on, leads = mounts.split(clue)
        if on is None:
            continue
        before, runs = leads[: clue.data["before"]], leads[clue.data["before"] :]
        method = "ANY" if clue.data["method"] == "ALL" else clue.data["method"]
        for path in mounts.paths(on, clue.data["path"]):
            functions = _functions(runs, values), _functions(before, values)
            yield Entry("route", method, path, clue.file, clue.lines[0], clue.node, *functions)


def _viewed(noted):
    """
    List the routes of Django whose view is a class.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.

    Yields
    ------
    Entry
        One for each web method that the class has code for in this repo, or one for all of them when it has none.
    """
    mounts = Mounts(noted) if "view" in noted else None
    for clue in noted.get("view", ()):
        on, leads = mounts.split(clue)
        own = [(answer, lead[1]) for answer, lead in zip(clue.data["answers"], leads, strict=True) if lead[0] == "function"]
        for path in mounts.paths(on, clue.data["path"]) if on else ():
            for (method, end), node in own:
                yield Entry("route", method, joined(path, end), clue.file, clue.lines[0], clue.node, (node,))
            if not own:
                yield Entry("route", "ANY", path, clue.file, clue.lines[0], clue.node, ())


def _answered(noted):
    """
    List the routes of NestJS.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.

    Yields
    ------
    Entry
        A route each, once for each full path.
    """
    apps = Apps(noted.get("app", ()))
    for clue in noted.get("action", ()):
        for path in apps.paths(clue):
            yield Entry("route", clue.data["method"], path, clue.file, clue.lines[0], clue.node, (clue.node,))


def _started(noted, values):
    """
    List what queues and clocks start.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.
    values : dict
        As in `_functions`.

    Yields
    ------
    Entry
        One for each queue or schedule and its code.
    """
    meanings = Meanings(noted)
    for clue, job, on, leads, makers in Jobs(noted).all():
        functions = _functions(leads, values) or _functions(makers, values)
        name, named = meanings.of(clue.file, job["name"]), not meanings.is_open(clue.file, on)
        yield Entry(job["kind"], name, meanings.of(clue.file, on), clue.file, clue.lines[0], clue.node, functions, named=named)
