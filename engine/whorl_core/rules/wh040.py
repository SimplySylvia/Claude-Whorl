"""WH040: a background job that overwrites the status that a request has set in the meantime."""

from ..machines.carriers import carriers
from ..machines.diagram import plain, writer
from .boxes import call_box, function_picture
from .rule import Hit, Rule
from .starts import Starts

MOST = 5
"""How many more changes of the job are shown."""


def _hits(db):
    """
    Show each status that a request and a job race for.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each status, at the first job that overwrites one that only a request sets.
    """
    starts, found = None, []
    for carrier in carriers(db):
        sets = [use for use in carrier.uses if use.how == "sets" and use.state] if carrier.kind == "column" else []
        if len({use.state for use in sets}) < 2 or all(use.picks for use in sets):
            continue
        starts = starts or Starts(db)
        jobs = [use for use in sets if starts.of(use.node) and "route" not in starts.of(use.node)]
        theirs = {carrier.start, *(use.state for use in jobs)}
        asked = [use for use in sets if set(starts.of(use.node)) == {"route"} and use.state not in theirs]
        races = [(use, job) for job in jobs if not job.picks for use in asked if use.state not in job.never]
        if races:
            use, job = races[0]
            others = list(dict.fromkeys(other for _, other in races if other != job))
            found.append((job.file, job.line, carrier.name, (carrier, use, job, next(iter(starts.of(job.node))), others[:MOST])))
    for *_, race in sorted(found, key=lambda one: one[:3]):
        yield _hit(db, *race)


def _hit(db, carrier, first, last, kind, others):
    """
    Describe one.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    carrier : machines.carriers.Carrier
        The status.
    first, last : machines.carriers.Use
        The change that a request makes and the one that the job makes.
    kind : str
        What starts the job: ``queue`` or ``timer``.
    others : list of machines.carriers.Use
        More changes by jobs that overwrite it.

    Returns
    -------
    rule.Hit
        What to report.
    """
    code, other = function_picture(db, last.node), function_picture(db, first.node)
    was, becomes = plain(first.state), plain(last.state)
    path = [
        (call_box(other, first.line)["id"], f"a request sets {carrier.name} to {was} ({first.file}:{first.line})"),
        (call_box(code, last.line)["id"], f"the job sets it to {becomes} all the same (L{last.line})"),
    ]
    why = [
        f"A request can set {carrier.name} to {was} while {writer(db, last.node)} runs, which a {kind} starts.",
        f"{writer(db, last.node)} then sets it to {becomes}, and its query doesn't ask what the status is by then. {was} is lost.",
    ]
    marks = [
        {"line": last.line, "kind": "cause", "step": 2, "note": f"sets {becomes}, whatever the status is by now"},
        {"file": first.file, "line": first.line, "kind": "cause", "step": 1, "note": f"sets {was}"},
    ]
    marks += [{"file": use.file, "line": use.line, "kind": "effect", "note": f"sets {plain(use.state)} the same way"} for use in others]
    return Hit(code, path, why, marks, "med", carrier.name, other)


RULE = Rule(
    "WH040",
    "Job that overwrites what a request has set",
    "high",
    (
        "The job may be stopped before the request changes the status.",
        "A lock around both changes may keep them apart.",
        "The database may refuse the change, with a trigger or a constraint.",
    ),
    _hits,
)
"""The rule."""
