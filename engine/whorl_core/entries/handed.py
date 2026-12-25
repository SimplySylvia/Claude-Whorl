"""Find out which code picks up the work that a call hands out."""

from typing import NamedTuple

from .find import noted_in
from .texts import Meanings


class Handed(NamedTuple):
    """
    Work that a call hands out.

    Attributes
    ----------
    node : str
        The id of the function with the call.
    to : str
        The queue, the task or the event.
    job : str
        What the job is called. Empty when it has no name, or one that is only known when the code runs.
    picked_up : tuple of find.Entry
        What starts with it. Without a job's name, all that the queue starts. Empty when that isn't in this repo.
    """

    node: str
    to: str
    job: str
    picked_up: tuple


def handed_out(db, found):
    """
    List the work that is handed out by calls, where the queue or the event has a name that stays the same.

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
        if job is not None and data["call"].rpartition(".")[2] in ("add", "addBulk"):
            starts = [entry for entry in starts if entry.method in ("", "*", job)]
        work.setdefault((clue.file, clue.lines[0], data["call"]), []).append(Handed(clue.node, to, job or "", tuple(starts)))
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
