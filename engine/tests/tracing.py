"""Write traces as OpenTelemetry writes them, for the tests of what an app did while it ran."""

import json

HOUR = 3600 * 10**9
"""An hour, in nanoseconds."""

NOW = 500_000 * HOUR + 60 * 10**9
"""When the spans of a test begin, unless it says otherwise."""


def span(name, id, parent=None, kind=1, start=NOW, ms=10, failed=False, by="app", service="shop", **facts):
    """
    Make one span.

    Parameters
    ----------
    name : str
        Its name.
    id : str
        Its own id. All spans are in one trace.
    parent : str, optional
        The id of the span it was done for.
    kind : int, optional
        The number of its kind. By default, internal.
    start : int, optional
        When it began, in nanoseconds since 1970.
    ms : float, optional
        How long it took.
    failed : bool, optional
        Whether it failed.
    by : str, optional
        What made it.
    service : str, optional
        The service it ran in.
    **facts : str or int
        Its attributes, with ``__`` for each dot in a name.

    Returns
    -------
    dict
        An OTLP message with only this span.
    """
    made = {"traceId": "t1", "spanId": id, "name": name, "kind": kind, "attributes": _facts(facts)}
    made |= {"startTimeUnixNano": str(start), "endTimeUnixNano": str(start + int(ms * 1e6)), "status": {"code": 2} if failed else {}}
    made |= {"parentSpanId": parent} if parent else {}
    about = {"attributes": _facts({"service__name": service})}
    return {"resourceSpans": [{"resource": about, "scopeSpans": [{"scope": {"name": by}, "spans": [made]}]}]}


def write_traces(path, *spans):
    """
    Write spans to a file, one message on each line.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    *spans : dict
        Messages from `span`.

    Returns
    -------
    pathlib.Path
        The file.
    """
    path.write_text("".join(json.dumps(one) + "\n" for one in spans), encoding="utf-8")
    return path


def _facts(facts):
    """
    Write attributes.

    Parameters
    ----------
    facts : dict of str to (str or int)
        Their values, with ``__`` for each dot in a name.

    Returns
    -------
    list of dict
        As OTLP has them.
    """
    return [
        {"key": name.replace("__", "."), "value": {"intValue": str(value)} if isinstance(value, int) else {"stringValue": value}}
        for name, value in facts.items()
    ]
