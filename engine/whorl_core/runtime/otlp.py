"""Read the spans in a file that OpenTelemetry wrote."""

import gzip
import json
from typing import NamedTuple

KINDS = ("unspecified", "internal", "server", "client", "producer", "consumer")
"""The kinds of a span, by their number."""

FAILED = (2, "STATUS_CODE_ERROR")
"""How a span's status says that it failed. Some writers give the name and not the number."""


class NotTraces(Exception):
    """The file holds no spans that Whorl can read."""


class Span(NamedTuple):
    """
    One thing an app did, with when and how long.

    Attributes
    ----------
    id : str
        Its trace and its own id, with a ``/`` in between.
    parent : str or None
        The same of the span it was done for. None at the start of a trace.
    name : str
        Its name, which may hold anything.
    kind : str
        One of `KINDS`.
    start : int
        When it began, in nanoseconds since 1970.
    ms : float
        How long it took.
    failed : bool
        Whether it says that it failed.
    library : str
        What made the span: an instrumentation package, or a name the app chose.
    facts : dict
        Its attributes, by name.
    about : dict
        The attributes of the service it ran in.
    """

    id: str
    parent: str
    name: str
    kind: str
    start: int
    ms: float
    failed: bool
    library: str
    facts: dict
    about: dict


def read_spans(path):
    """
    Read every span in a file.

    Parameters
    ----------
    path : pathlib.Path
        OTLP as JSON: one object, or one on each line as the collector's file exporter writes them. It may be gzipped.

    Yields
    ------
    Span
        Each span that has ended, in the order of the file.

    Raises
    ------
    NotTraces
        When something in it isn't OTLP as JSON.
    """
    with open(path, "rb") as file:
        zipped = file.read(2) == b"\x1f\x8b"
    try:
        with gzip.open(path, "rt", encoding="utf-8") if zipped else open(path, encoding="utf-8") as file:
            for sent in _objects(file):
                for service in sent["resourceSpans"]:
                    yield from _spans(service)
    except (ValueError, KeyError, TypeError, AttributeError, EOFError, gzip.BadGzipFile) as e:
        raise NotTraces(f"{path} isn't a file of OpenTelemetry traces in JSON (OTLP)") from e


def _objects(file):
    """
    Read the JSON objects in a file.

    Parameters
    ----------
    file : io.TextIOBase
        The open file.

    Yields
    ------
    dict
        Each object that isn't about metrics or logs, which a collector may write to the same file. A last line that was cut off,
        because the file is still being written, is left out.
    """
    first = file.readline()
    try:
        lines = [json.loads(first)] if first.strip() else []
    except ValueError:  # one object, spread over many lines
        yield json.loads(first + file.read())
        return
    yield from (sent for sent in lines if "resourceMetrics" not in sent and "resourceLogs" not in sent)
    for line in file:
        try:
            sent = json.loads(line) if line.strip() else {"resourceSpans": []}
        except ValueError:
            if line.endswith("\n"):
                raise
            return
        if "resourceMetrics" not in sent and "resourceLogs" not in sent:
            yield sent


def _spans(service):
    """
    Read the spans of one service.

    Parameters
    ----------
    service : dict
        One of ``resourceSpans``.

    Yields
    ------
    Span
        Each span that has ended.
    """
    about = _facts(service.get("resource", {}))
    for scope in service.get("scopeSpans", ()):
        library = scope.get("scope", {}).get("name", "")
        for span in scope.get("spans", ()):
            start, end = int(span["startTimeUnixNano"]), int(span.get("endTimeUnixNano", 0))
            if end < start:
                continue
            trace, parent, kind = span["traceId"], span.get("parentSpanId"), span.get("kind", 0)
            yield Span(
                id=f"{trace}/{span['spanId']}",
                parent=f"{trace}/{parent}" if parent else None,
                name=span.get("name", ""),
                kind=KINDS[kind] if isinstance(kind, int) and kind < len(KINDS) else str(kind).removeprefix("SPAN_KIND_").lower(),
                start=start,
                ms=(end - start) / 1e6,
                failed=span.get("status", {}).get("code") in FAILED,
                library=library,
                facts=_facts(span),
                about=about,
            )


def _facts(owner):
    """
    Read attributes.

    Parameters
    ----------
    owner : dict
        A span or a resource.

    Returns
    -------
    dict of str to (str or int or float or bool)
        Those with one plain value, by name.
    """
    facts = {}
    for fact in owner.get("attributes", ()):
        for how, value in fact.get("value", {}).items():
            if how == "intValue":
                facts[fact["key"]] = int(value)  # JSON writes a long number as text
            elif how in ("stringValue", "doubleValue", "boolValue"):
                facts[fact["key"]] = value
    return facts
