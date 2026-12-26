"""The slowest traces as play-throughs."""

import pytest

from whorl_core.runtime.play import playthroughs


def row(node=None, name="SELECT items", ms=5, start=0, **more):
    """
    Write a row of a trace.

    Parameters
    ----------
    node : str, optional
        Its box. By default, it has none.
    name : str, optional
        What was done.
    ms, start : float, optional
        How long it took, and when it began.
    **more : object
        ``times`` or ``error``.

    Returns
    -------
    dict
        As graph.json's schema has it.
    """
    step = {"service": "PostgreSQL", "name": name, "start_ms": start, "duration_ms": ms, "error": False, "depth": 0, **more}
    return step | ({"node": node} if node else {})


@pytest.fixture
def played():
    """
    Play a trace on a small map.

    Returns
    -------
    collections.abc.Callable
        Takes the rows after the request itself, and what the request's own row says. Gives the play-throughs.
    """
    labels = {"f#in": "GET /", "f#ask": "ask", "f#loop": "for", "f#query": "query", "f#out": "Reply", "fn-a#fn": "list()", "g#in": "GET /g"}
    boxes = [{"id": id, "label": label} for id, label in labels.items()]
    boxes[0]["opens"] = ["fn-a"]
    wires = [("f#in", "f#ask"), ("f#ask", "f#loop"), ("f#loop", "f#query"), ("f#query", "f#loop"), ("f#query", "f#out")]

    def play(*rows, metrics=(), first="f#in", **more):
        """
        Write the play-throughs.

        Parameters
        ----------
        *rows : dict
            From `row`.
        metrics : tuple of dict, optional
            The numbers of boxes.
        first : str, optional
            The box of the request.
        **more : object
            More about the request.

        Returns
        -------
        list of dict
            As graph.json's schema has them.
        """
        spans = [row(first, "GET /", 100, **more), *rows]
        trace = {"id": "1", "graph": "f", "title": "GET /", "when": "today", "total_ms": 100, "spans": spans}
        runtime = {"source": "OpenTelemetry", "window": "24 h", "metrics": metrics, "traces": [trace]}
        return playthroughs({"nodes": boxes, "edges": [{"from": a, "to": b} for a, b in wires], "runtime": runtime})

    return play


def test_each_step_comes_along_the_wires_from_the_one_before(played):
    (play,) = played(row("fn-a#fn", "list"), row("f#ask", ms=20, start=1), row(name="GET"), row("f#query", ms=70, start=21, times=200))
    assert (play["id"], play["starts_for"], play["source"]) == ("f", ["f", "fn-a"], "The slowest time in 24 h, today · OpenTelemetry")
    assert [(step["node"], step.get("from"), step["at_ms"]) for step in play["steps"]] == [
        ("f#in", None, 0), ("f#ask", "f#in", 1), ("f#query", "f#loop", 21), ("f#out", "f#query", 100),
    ]
    assert [step["text"] for step in play["steps"]] == [
        "PostgreSQL: GET / takes 100 ms in all.",
        "PostgreSQL: SELECT items takes 20 ms.",
        "PostgreSQL: SELECT items runs 200 times and takes 70 ms in all.",
        "Done after 100 ms.",
    ]


def test_a_step_is_only_slow_when_its_request_is_over_its_budget(played):
    rows = row("f#ask", ms=20), row("f#query", ms=70)
    number = {"node": "f#in", "p95_ms": 100, "calls_per_s": 1, "error_pct": 0}
    assert not any("slow" in step for step in played(*rows, metrics=(number,))[0]["steps"])
    assert not any("slow" in step for step in played(*rows, metrics=({**number, "budget_ms": 200},))[0]["steps"])
    assert [step["node"] for step in played(*rows, metrics=({**number, "budget_ms": 50},))[0]["steps"] if "slow" in step] == ["f#query"]


def test_a_request_that_failed_has_no_reply(played):
    steps = played(row("f#ask", error=True), error=True)[0]["steps"]
    assert [(step["node"], step.get("error")) for step in steps] == [("f#in", True), ("f#ask", True)]
    assert steps[1]["text"] == "PostgreSQL: SELECT items fails after 5.0 ms."


def test_a_step_in_another_request_starts_there(played):
    steps = played(row("g#in", "GET /g"), row("f#ask"))[0]["steps"]
    assert [(step["node"], step.get("from")) for step in steps[:3]] == [("f#in", None), ("g#in", None), ("f#ask", "f#in")]


def test_a_trace_that_starts_nowhere_on_the_map_is_not_played(played):
    assert played(row("f#ask"), first=None) == []
