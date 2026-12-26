"""The outline of the slowest time that a request was done."""

import pytest
from tracing import HOUR, NOW, span, write_traces
from whorl_core.runtime.otlp import read_spans
from whorl_core.runtime.places import Places
from whorl_core.runtime.slowest import MOST_ROWS
from whorl_core.runtime.total import total

ASKED = {"kind": 2, "http__request__method": "GET", "http__route": "/"}
"""What a request says."""


@pytest.fixture
def outlines(tmp_path):
    """
    Outline the traces of a test.

    Parameters
    ----------
    tmp_path : pathlib.Path
        A folder of the test's own.

    Returns
    -------
    collections.abc.Callable
        Takes messages from `tracing.span`. Gives the outlines, the oldest first.
    """

    def outline(*spans):
        """
        Add the spans up.

        Parameters
        ----------
        *spans : dict
            Messages from `tracing.span`.

        Returns
        -------
        list of slowest.Outline
            The outlines.
        """
        found = total(read_spans(write_traces(tmp_path / "t.jsonl", *spans)), Places([], [], []), 24).slowest
        return [found[key] for key in sorted(found, key=lambda key: key[1])]

    return outline


def _rows(outline):
    """
    Write an outline in short.

    Parameters
    ----------
    outline : slowest.Outline
        The outline.

    Returns
    -------
    list of tuple
        The depth, the name, how often, when and how long of each row but the first.
    """
    return [(row.depth, row.thing.name, row.times, row.start_ms, row.ms) for row in outline.rows[1:]]


def test_the_same_thing_done_again_is_one_row_until_the_last_one_ends(outlines):
    ms = 1_000_000
    [outline] = outlines(
        span("GET", "a", ms=100, **ASKED),
        span("price", "c", "a", start=NOW + 50 * ms, ms=10),
        span("price", "b", "a", start=NOW + 20 * ms, ms=10, failed=True),
        span("tcp.connect", "n", "a", by="@opentelemetry/instrumentation-net"),
        span("read", "d", "n", start=NOW + 5 * ms, ms=1),
        span("look", "e", "b", start=NOW + 21 * ms, ms=1),
        span("look", "f", "c", start=NOW + 51 * ms, ms=1),
    )
    assert _rows(outline) == [(1, "read", 1, 5, 1), (1, "price", 2, 20, 40), (2, "look", 2, 21, 31)]
    assert [row.failed for row in outline.rows] == [0, 0, 1, 0]


def test_a_job_put_on_a_queue_is_not_part_of_the_request(outlines):
    job = {"kind": 5, "bullmq__queue__operation": "process", "bullmq__queue__name": "mails"}
    found = outlines(span("GET", "a", ms=5, **ASKED), span("job", "b", "a", ms=900, **job))
    assert sorted((one.ms, len(one.rows)) for one in found) == [(5, 1), (900, 1)]


def test_there_is_one_for_each_hour(outlines):
    asked = (("a", 0, 1), ("b", 0, 3), ("c", 2, 2))
    found = outlines(*(span("GET", id, start=NOW - back * HOUR, ms=ms, **ASKED) for id, back, ms in asked))
    assert [one.ms for one in found] == [2, 3]


def test_an_odd_file_does_no_harm(outlines):
    words = [one + other for one in "abcdefghij" for other in "klmnopqrst"]
    many = [span(f"step {word}", word, "a") for word in words]
    [outline] = outlines(span("GET", "a", "a", **ASKED), *many)
    assert len(outline.rows) == MOST_ROWS
    assert outline.trace == ""  # "t1" is no id that OpenTelemetry would make
