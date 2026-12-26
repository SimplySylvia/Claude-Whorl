"""WH043: work that starts by itself, on a part that stands still between requests."""

import re

from ..platform.idle import ABOUT, BY_ITSELF, WRITTEN
from .boxes import call_box, function_picture
from .deployed import deployed, uses_of
from .rule import Hit, Rule

STARTS = {
    "BullMQ": (r"bullmq", "Worker"),
    "Bull": (r"bull", "process"),
    "NestJS": (r"@nestjs/(bull|bullmq)", "Processor"),
    "NestJS Schedule": (r"@nestjs/schedule", "Cron|Interval"),
    "node-cron": (r"node-cron", "schedule"),
    "cron": (r"cron", "CronJob"),
    "node-schedule": (r"node-schedule", "scheduleJob"),
    "pg-boss": (r"pg-boss", "work"),
    "Graphile Worker": (r"graphile-worker", "run|runTaskList"),
    "Temporal": (r"@temporalio/worker", "create"),
    "Agenda": (r"agenda|@hokify/agenda", "define"),
}
"""What waits for work or for a time, by its name: the package, and the last part of the calls that start it."""


def _hits(db):
    """
    Show each app that waits for work where it can't.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each app, with the first place in its code.
    """
    found = [(place, app, part) for place in deployed(db) for app, part in _still(place)]
    if not found:
        return
    uses, calls = uses_of(db), _calls(db)
    for place, app, part in found:
        nodes = uses[app].nodes if app in uses else ()
        own = [call for call in calls if call[0] in nodes]
        if own:
            yield _hit(db, place, app, part, own)


def _still(place):
    """
    List the apps that only run while they answer.

    Parameters
    ----------
    place : deployed.Deployed
        The platform.

    Returns
    -------
    list of tuple of (str, platform.parts.Part)
        The app's folder and the part. An app isn't there when it also runs on a part that goes on, since that one may do the work.
    """
    runners = {}
    for part in place.platform.parts:
        if part.address in place.runs:
            runners.setdefault(place.runs[part.address], []).append(part)
    return [(app, own[0]) for app, own in sorted(runners.items()) if all(_fact(part) for part in own)]


def _fact(part):
    """
    Read what a part does between requests.

    Parameters
    ----------
    part : platform.parts.Part
        The part.

    Returns
    -------
    platform.facts.Fact or None
        What `platform.idle` found. None when it goes on, or isn't known.
    """
    return next((fact for fact in part.facts if fact.about == ABOUT), None)


def _calls(db):
    """
    List the calls that wait for work or for a time.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of tuple of (str, str, int, str)
        The function, its file, the line and what waits, in the order of the files.
    """
    rows = db.execute(
        "SELECT caller, file, line, calls.name, to_name FROM calls JOIN nodes ON nodes.id = caller WHERE leads = 'package'"
        " ORDER BY file, line, number"
    )
    return [
        (node, file, line, about)
        for node, file, line, name, package in rows
        for about, (of, starts) in STARTS.items()
        if re.fullmatch(of, package) and re.fullmatch(starts, name.rpartition(".")[2])
    ]


def _hit(db, place, app, part, calls):
    """
    Describe one app.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    place : deployed.Deployed
        The platform.
    app : str
        The app's folder.
    part : platform.parts.Part
        What runs it.
    calls : list of tuple
        What waits in its code, from `_calls`.

    Returns
    -------
    rule.Hit
        What to report.
    """
    (node, file, line, waits), fact, name = calls[0], _fact(part), place.names[app]
    code = function_picture(db, node)
    said = f"{part.about} has no CPU between requests" + (" by default, and no file changes that" if fact.says == BY_ITSELF else "")
    path = [
        (call_box(code, line)["id"], f"{name} waits for work with {waits} ({file}:{line})"),
        (place.box(part), f"it runs on {part.name}. {said} ({fact.file}:{fact.line})"),
    ]
    why = [
        f"No request starts this work, so it stands still until one comes. {part.about} may also end the program while none does.",
        f"That is how {part.about} works: {WRITTEN[part.about]}",
    ]
    if len(calls) > 1:
        why.append(f"{len(calls)} places in {name} wait like this. This is the first.")
    marks = [
        {"file": fact.file, "line": fact.line, "kind": "cause", "step": 2, "note": said},
        {"file": file, "line": line, "kind": "cause", "step": 1, "note": f"waits for work with {waits}"},
    ]
    picture = {**place.picture, "graph": {**place.picture["graph"], "file": fact.file}}
    return Hit(picture, path, why, marks, "high", f"{app} {part.address}", code)


RULE = Rule(
    "WH043",
    "Worker that stands still between requests",
    "high",
    (
        "A setting may keep the worker from starting on this part.",
        "Requests may come so often that the worker is hardly ever still.",
        "The setting may have been changed by hand, in the cloud's own console.",
    ),
    _hits,
)
"""The rule."""
