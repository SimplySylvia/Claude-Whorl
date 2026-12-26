"""Find out which code goes on with the work of a call: a worker, or a route of an app in the repo."""

import re
from typing import NamedTuple

from .answers import answered
from .find import noted_in
from .texts import Meanings

PACKAGE = re.compile(r"(.*/)?(package\.json|pyproject\.toml|Pipfile|requirements\.txt)")
"""A file that lists what a package needs, with its folder."""


class Handed(NamedTuple):
    """
    Work that a call hands out, or a web address that it asks for.

    Attributes
    ----------
    node : str
        The id of the function with the call.
    to : str
        The queue, the task or the event. For an address the route, such as ``GET /users/:id``.
    job : str
        What the job is called. Empty when it has no name, or one that is only known when the code runs.
    picked_up : tuple of find.Entry
        What starts with it. Without a job's name, all that the queue starts. Empty when that isn't in this repo.
    way : str
        The kind of wire that shows it: ``emits``, or ``http_call`` for an address.
    """

    node: str
    to: str
    job: str
    picked_up: tuple
    way: str = "emits"


def handed_out(db, found):
    """
    List the work that is handed out by calls, where the queue, the event or the address stays the same.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    found : list of find.Entry
        Where work enters.

    Returns
    -------
    dict of tuple of (str, int, str) to list of Handed
        By the call's file, its line, and what is called there as it is written.
    """
    noted, waiting = noted_in(db), {}
    for entry in found:
        if entry.kind == "queue" and entry.named:
            waiting.setdefault(entry.path, []).append(entry)
    meanings, queues, work = Meanings(noted), _queues(noted), {}
    for clue in noted.get("send", ()):
        data = clue.data
        if "to" in data:
            to = meanings.fixed(clue.file, *data["to"])
        else:
            kind, node, file, name = clue.leads[0]
            made = queues.get(node) if kind == "function" else queues.get((file, name)) if kind == "value" else None
            to = made and meanings.fixed(made.file, made.data["on"], made.data["sure"])
        if not to:
            continue
        job = meanings.fixed(clue.file, *data["job"]) if data["job"] else ""
        starts = waiting.get(to, ())
        if clue.file.endswith(".py") and clue.leads:  # a task is its function: two in other files may have the same name
            starts = [entry for entry in starts if clue.leads[0][1] in entry.runs]
        if job is not None and data["call"].rpartition(".")[2] in ("add", "addBulk"):
            starts = [entry for entry in starts if entry.method in ("", "*", job)]
        work.setdefault((clue.file, clue.lines[0], data["call"]), []).append(Handed(clue.node, to, job or "", tuple(starts)))
    packages = [listed[1] or "" for (path,) in db.execute("SELECT path FROM files") if (listed := PACKAGE.fullmatch(path))]
    for clue, routes in answered(noted, found, packages):
        name = f"{clue.data['method'] or routes[0].method} {routes[0].path}"
        handed = Handed(clue.node, name, "", tuple(routes), "http_call")
        work.setdefault((clue.file, clue.lines[0], clue.data["call"]), []).append(handed)
    return work


def _queues(noted):
    """
    List the places that keep a queue, or make one.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.

    Returns
    -------
    dict of (tuple of (str, str) or str) to rules.clues.Kept
        By the file and the variable, or by the id of the function. One that makes several queues isn't there.
    """
    kept, made = {}, {}
    for clue in noted.get("queue", ()):
        if clue.data["variable"]:
            kept[clue.file, clue.data["variable"]] = clue
        made.setdefault(clue.node, []).append(clue)
    return kept | {node: found[0] for node, found in made.items() if len(found) == 1}
