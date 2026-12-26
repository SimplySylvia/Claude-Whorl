"""Say what a span is about, in words that are the same each time the app does it."""

import hashlib
import json
from typing import NamedTuple

from .clean import clean_name, clean_query, name_query

KINDS = ("request", "job", "send", "call", "query", "code")
"""What a thing can be: a request that was answered, a job from a queue that was done, work put on a queue, a request to another
service, a question to a database, or a piece of the app's own code."""

LIBRARIES = ("@opentelemetry/instrumentation-", "@prisma/instrumentation", "next.js")
"""How the names begin of what makes spans about a library's own work."""

HANDLERS = {"router.type": "router.name", "express.type": "express.name"}
"""Where Express's spans say what kind of function ran, and what it is called."""

QUEUE_WORK = {"add": "send", "addBulk": "send", "process": "job"}
"""What of BullMQ's work is about a job. The rest is how it keeps its queue."""


class Thing(NamedTuple):
    """
    Something an app does again and again.

    Attributes
    ----------
    service : str
        The service that does it.
    env : str
        Where that runs, such as ``production``. Empty when the traces don't say.
    kind : str
        One of `KINDS`.
    how : str
        A request's web method, or the kind of database or queue.
    name : str
        A request's route, a queue, another service's host, a query in two words, or a function. Empty for a request to an address
        that no route is known for.
    detail : str
        The query without its values, or the name of the job.
    file : str
        The file in the repo that the traces name, or empty.
    line : int
        The line there, or 0.
    """

    service: str
    env: str
    kind: str
    how: str
    name: str
    detail: str = ""
    file: str = ""
    line: int = 0

    def id(self):
        """
        Make its id.

        Returns
        -------
        str
            The same for the same thing in every read.
        """
        return "rt-" + hashlib.sha1(json.dumps(self).encode()).hexdigest()[:12]


def thing_of(span, places):
    """
    Say what a span is about.

    Parameters
    ----------
    span : otlp.Span
        The span.
    places : places.Places
        What the repo has, to find the route and the file.

    Returns
    -------
    Thing or None
        The thing, or None for a library's own work, such as opening a connection.

    Notes
    -----
    Only the attributes named in this file are ever read. An address, a header, a query's values and what an error says may hold
    something about a person, so none of them gets further than here.
    """
    facts, about = span.facts, span.about
    base = about.get("service.name", ""), about.get("deployment.environment.name", about.get("deployment.environment", ""))
    system = facts.get("db.system.name", facts.get("db.system"))
    method = facts.get("http.request.method", facts.get("http.method"))
    if system is not None:
        return _query(base, system, facts)
    if "bullmq.queue.operation" in facts:
        kind = QUEUE_WORK.get(facts["bullmq.queue.operation"])
        job = clean_name(facts.get("bullmq.job.name", ""))
        return Thing(*base, kind, "bullmq", clean_name(facts.get("bullmq.queue.name", "")), job) if kind else None
    if "messaging.system" in facts:
        return _message(base, span)
    if method is not None and span.kind == "server":
        return Thing(*base, "request", method, _route(facts, method, places))
    if method is not None and span.kind == "client":
        return Thing(*base, "call", method, facts.get("server.address", facts.get("net.peer.name", "")), facts.get("url.template", ""))
    return _code(base, span, places)


def _query(base, system, facts):
    """
    Describe a question to a database.

    Parameters
    ----------
    base : tuple of str
        The service, and where it runs.
    system : str
        The database.
    facts : dict
        The span's attributes.

    Returns
    -------
    Thing or None
        The query. None for work around one, such as taking a connection.
    """
    text = facts.get("db.query.text", facts.get("db.statement", ""))
    does = facts.get("db.operation.name", facts.get("db.operation", ""))
    on = facts.get("db.collection.name", facts.get("db.sql.table", facts.get("db.mongodb.collection", "")))
    if does and (on or not text or system in ("redis", "memcached", "mongodb")):
        text = text if on and system not in ("redis", "memcached", "mongodb") else ""
        return Thing(*base, "query", system, clean_name(f"{does} {on}"), clean_query(text, system))
    if not text:
        return None
    if system in ("redis", "memcached", "mongodb"):  # a command and then its values, with nothing between them to go by
        return Thing(*base, "query", system, clean_name(text.split()[0] if text.split() else ""))
    text = clean_query(text, system)
    return Thing(*base, "query", system, name_query(text), text)


def _message(base, span):
    """
    Describe work with a queue, as OpenTelemetry's own words for queues say it.

    Parameters
    ----------
    base : tuple of str
        The service, and where it runs.
    span : otlp.Span
        The span.

    Returns
    -------
    Thing or None
        The work. None for what is about the queue and not about a job, such as asking for the next one.
    """
    facts = span.facts
    does = facts.get("messaging.operation.type", facts.get("messaging.operation", ""))
    kind = {"producer": "send", "consumer": "job"}.get(span.kind)
    kind = {"send": "send", "publish": "send", "process": "job"}.get(does, None if does else kind)
    on = facts.get("messaging.destination.template", facts.get("messaging.destination.name", facts.get("messaging.destination", "")))
    if facts.get("messaging.destination.temporary") or facts.get("messaging.destination.anonymous"):
        on = facts.get("messaging.destination.template", "")
    return Thing(*base, kind, facts["messaging.system"], clean_name(on)) if kind else None


def _route(facts, method, places):
    """
    Find the route of a request.

    Parameters
    ----------
    facts : dict
        The span's attributes.
    method : str
        The web method.
    places : places.Places
        What the repo has.

    Returns
    -------
    str
        The route as the traces name it, or else the one in the repo that the address fits. Empty when none does: then the address
        may hold a name or a key, and isn't kept.
    """
    if route := facts.get("http.route", facts.get("next.route")):
        return "/" + route.strip("/")
    return places.route(method, str(facts.get("url.path", facts.get("http.target", ""))).partition("?")[0])


def _code(base, span, places):
    """
    Describe a piece of code.

    Parameters
    ----------
    base : tuple of str
        The service, and where it runs.
    span : otlp.Span
        The span.
    places : places.Places
        What the repo has.

    Returns
    -------
    Thing or None
        The function it names, or what the app itself called the span. None for a library's own work.
    """
    facts = span.facts
    name = facts.get("code.function.name", facts.get("code.function", facts.get("nestjs.callback")))
    if (group := facts.get("code.namespace", facts.get("nestjs.controller"))) and name and "." not in name:
        name = f"{group}.{name}"
    for kind, called in HANDLERS.items():
        if facts.get(kind) == "request_handler" and "/" not in facts.get(called, "/") and facts[called] != "<anonymous>":
            name = facts[called]
    file, line = places.file(facts.get("code.file.path", facts.get("code.filepath", ""))), 0
    if file:
        line = facts.get("code.line.number", facts.get("code.lineno", 0)) if places.same_lines(facts) else 0
    if name is None and span.library.startswith(LIBRARIES):
        return None
    return Thing(*base, "code", "", clean_name(name or span.name), "", file, line)
