import pytest
from tracing import HOUR, NOW, span, write_traces
from whorl_core.entries.find import Entry
from whorl_core.runtime import total as adding
from whorl_core.runtime.otlp import read_spans
from whorl_core.runtime.places import Places
from whorl_core.runtime.total import total

REPO = Places(
    [Entry("route", "GET", "/users/:id", "src/users.ts", 3, "fn-1", ()), Entry("route", "GET", "/health", "src/app.ts", 3, "fn-2", ())],
    ["src/users.ts", "src/app.ts", "src/a/index.ts", "src/b/index.ts"],
    [""],
)
"""What the repo of these tests has."""


@pytest.fixture
def add(tmp_path):
    """
    Add spans up.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Where the file is written.

    Returns
    -------
    collections.abc.Callable
        Takes messages from `tracing.span`, and gives `total.Totals`.
    """
    return lambda *spans, hours=24: total(read_spans(write_traces(tmp_path / "t.jsonl", *spans)), REPO, hours)


@pytest.fixture
def named(add):
    """
    Say what one span is about.

    Parameters
    ----------
    add : collections.abc.Callable
        The fixture above.

    Returns
    -------
    collections.abc.Callable
        Takes what `tracing.span` takes after the name and the id, and gives the kind, how, name and detail, or None.
    """

    def what(name="x", **about):
        """
        Add one span up.

        Parameters
        ----------
        name : str, optional
            Its name.
        **about : object
            The rest of what `tracing.span` takes.

        Returns
        -------
        tuple of str or None
            The thing's kind, how, name and detail.
        """
        return next((tuple(thing[2:6]) for thing, _ in add(span(name, "a", **about)).numbers), None)

    return what


def test_a_request_goes_by_its_route(named):
    assert named(kind=2, http__request__method="GET", http__route="/users/:id") == ("request", "GET", "/users/:id", "")


def test_a_request_without_a_route_gets_the_one_in_the_repo(named):
    assert named(kind=2, http__method="GET", http__target="/users/ann?mail=ann") == ("request", "GET", "/users/:id", "")


def test_an_address_that_no_route_fits_is_not_kept(named):
    assert named("GET /x/ann", kind=2, http__request__method="GET", url__path="/x/ann") == ("request", "GET", "", "")


def test_a_request_to_another_service_goes_by_its_host(named):
    facts = {"http__request__method": "GET", "server__address": "api.stripe.com", "url__full": "https://api.stripe.com/v1/ann"}
    assert named(kind=3, **facts) == ("call", "GET", "api.stripe.com", "")


def test_a_query_goes_by_its_table_and_what_redis_is_sent_is_not_kept(named):
    asked = named(kind=3, db__system="postgresql", db__statement="SELECT a FROM b WHERE c = 'ann'")
    assert asked == ("query", "postgresql", "SELECT b", "SELECT a FROM b WHERE c = ?")
    assert named(kind=3, db__system="redis", db__statement="GET user:ann") == ("query", "redis", "GET", "")
    assert named(kind=3, db__system__name="mongodb", db__operation__name="find", db__collection__name="a") == ("query", "mongodb", "find a", "")


def test_work_for_a_queue_goes_by_the_queue(named):
    assert named(bullmq__queue__operation="add", bullmq__queue__name="mails", bullmq__job__name="hi") == ("send", "bullmq", "mails", "hi")
    assert named(kind=5, messaging__system="kafka", messaging__destination__name="orders") == ("job", "kafka", "orders", "")
    assert named(messaging__system="kafka", messaging__operation__type="receive", messaging__destination__name="orders") is None


def test_code_goes_by_its_function_and_its_file(add):
    facts = {"code__function__name": "loadUser", "code__file__path": "/srv/app/dist/users.js", "code__line__number": 9}
    [(thing, _)] = add(span("anything", "a", **facts)).numbers
    assert (thing.kind, thing.name, thing.file, thing.line) == ("code", "loadUser", "src/users.ts", 0)
    [(thing, _)] = add(span("anything", "a", **facts | {"code__file__path": "/srv/app/src/users.ts"})).numbers
    assert (thing.file, thing.line) == ("src/users.ts", 9)


def test_a_file_that_could_be_two_is_not_guessed():
    assert (REPO.file("/srv/index.js"), REPO.file("/srv/a/index.js"), REPO.file("/srv/node_modules/x/users.js")) == ("", "src/a/index.ts", "")


def test_the_handler_of_a_route_is_code_and_other_work_of_a_library_is_not(named):
    express = {"by": "@opentelemetry/instrumentation-router", "router__name": "getUser"}
    assert named(**express, router__type="request_handler") == ("code", "", "getUser", "")
    assert named(**express, router__type="middleware") is None


def test_a_link_passes_over_the_work_of_a_library(add):
    net = {"by": "@opentelemetry/instrumentation-net"}
    totals = add(span("one", "a"), span("tcp", "b", "a", **net), span("two", "c", "b"), span("two", "d", "b"), span("lost", "e", "gone"))
    assert [(one.name, other.name, count) for (one, other, _), count in totals.links.items()] == [("one", "two", 2)]
    assert (totals.spans, totals.inside) == (5, 1)


def test_what_failed_is_counted_by_its_status_too(add):
    asked = {"kind": 2, "http__request__method": "GET", "http__route": "/health"}
    codes = [add(span("a", "a", **asked, http__response__status_code=code)).numbers for code in (200, 404, 503)]
    assert [there.failed for numbers in codes for there in numbers.values()] == [0, 0, 1]


def test_only_the_hours_asked_for_count_from_the_newest_span(add):
    totals = add(span("a", "a"), span("a", "b", start=NOW - HOUR), span("a", "c", start=NOW - 3 * HOUR), hours=2)
    assert (sorted(hour for _, hour in totals.numbers), totals.first_hour, totals.old) == ([499_999, 500_000], 499_999, 1)
    assert (totals.first, totals.last) == (NOW - HOUR, NOW)


def test_too_many_names_are_left_out_and_counted(add, monkeypatch):
    monkeypatch.setattr(adding, "MOST_THINGS", 2)
    totals = add(*(span(name, name) for name in "abcda"))
    assert (len(totals.numbers), totals.crowded) == (2, 2)
