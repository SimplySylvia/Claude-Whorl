"""WH042: a job queue on a store that removes keys when it is full."""

import re

from ..platform.eviction import ABOUT, BY_ITSELF, DEFAULTS
from ..system.apps import find_apps
from ..system.known import service_of
from ..system.uses import find_uses, folders_of, settings_texts
from .boxes import call_box, function_picture
from .deployed import deployed, first_call
from .rule import Hit, Rule

LIBRARY = re.compile(r"(@nestjs/)?bull(mq)?")
"""Queues that keep their jobs as keys in Redis."""

MADE = ("Worker", "Queue", "registerQueue", "registerQueueAsync", "forRoot", "forRootAsync", "Processor")
"""The calls that make a queue, or what takes jobs from it."""

KEEPS = "noeviction"
"""The one policy that removes nothing."""

SAYS = "https://docs.bullmq.io/guide/going-to-production"
"""Where BullMQ writes that down."""


def _hits(db):
    """
    Show each queue that can lose its jobs.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each app and cache.
    """
    found = [(place, app, *pair) for place in deployed(db) for app in sorted({*place.runs.values()}) for pair in _risky(place, app)]
    if not found:
        return
    texts = settings_texts(db)
    uses = find_uses(db, folders_of(texts, find_apps(texts, "")), texts)
    for place, app, runner, cache in found:
        call = first_call(db, uses[app].nodes, LIBRARY, MADE) if app in uses else None
        if call:
            yield _hit(db, place, app, runner, cache, call)


def _risky(place, app):
    """
    List the caches of an app that remove keys.

    Parameters
    ----------
    place : deployed.Deployed
        The platform.
    app : str
        The app's folder.

    Returns
    -------
    list of tuple of (platform.parts.Part, platform.parts.Part)
        What runs the app, and the cache, once for each cache. None when one of its caches keeps all keys or doesn't say, since
        the queue may be in that one.
    """
    pairs = {}
    for runner, cache in place.reached(app, "cache"):
        pairs.setdefault(cache.address, (runner, cache))
    policies = [_policy(cache) for _, cache in pairs.values()]
    return [*pairs.values()] if all(fact and fact.says != KEEPS for fact in policies) else []


def _policy(cache):
    """
    Read what a cache does when it is full.

    Parameters
    ----------
    cache : platform.parts.Part
        The cache.

    Returns
    -------
    platform.facts.Fact or None
        What `platform.eviction` found. None when it isn't known.
    """
    return next((fact for fact in cache.facts if fact.about == ABOUT), None)


def _hit(db, place, app, runner, cache, call):
    """
    Describe one queue.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    place : deployed.Deployed
        The platform.
    app : str
        The app's folder.
    runner : platform.parts.Part
        What runs the app.
    cache : platform.parts.Part
        The cache.
    call : tuple
        Where the queue is made, from `deployed.first_call`.

    Returns
    -------
    rule.Hit
        What to report.
    """
    node, file, line, _, package = call
    fact, code, about = _policy(cache), function_picture(db, node), place.names[app]
    policy, any_key = fact.says.removesuffix(BY_ITSELF), fact.says.startswith("allkeys")
    library = service_of(package).name
    said = f"maxmemory-policy is {policy}" if policy == fact.says else f"no file sets maxmemory-policy, so it is {policy}"
    path = [
        (call_box(code, line)["id"], f"{about} keeps its jobs in Redis with {library} ({file}:{line})"),
        (place.box(runner), f"it runs on {runner.name} ({runner.about}), which is told about {cache.name}"),
        (place.box(cache), f"{cache.name} removes keys when it is full: {said} ({fact.file}:{fact.line})"),
    ]
    lost = (
        "Any key can go then, a job that waits for its turn too. Nothing says that it is gone."
        if any_key
        else f"Only keys with an end time go. {library} marks a job as taken with one, and a job that loses its mark can run twice."
    )
    why = [
        f"{cache.name} is {cache.about or 'Redis'} with {policy}. {lost}",
        f"BullMQ's guide says that only {KEEPS} is right for a queue: {SAYS}",
    ]
    if policy != fact.says and cache.about in DEFAULTS:
        why.append(f"{policy} is what {cache.about} does when nothing is said: {DEFAULTS[cache.about]}")
    marks = [
        {"file": fact.file, "line": fact.line, "kind": "cause", "step": 3, "note": said},
        {"file": file, "line": line, "kind": "cause", "step": 1, "note": f"jobs are kept in {cache.name}"},
    ]
    picture = {**place.picture, "graph": {**place.picture["graph"], "file": fact.file}}
    return Hit(picture, path, why, marks, "high" if any_key else "med", f"{app} {cache.address} {policy}", code)


RULE = Rule(
    "WH042",
    "Job queue on a store that removes keys when full",
    "med",
    (
        "The store may be so large that it is never full.",
        "The queue may be in another Redis, whose address isn't in these files.",
        "The setting may have been changed by hand, in the cloud's own console.",
    ),
    _hits,
)
"""The rule."""
