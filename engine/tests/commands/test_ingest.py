"""``whorl ingest``, run as a person runs it."""

import sqlite3
import subprocess

import pytest
from tracing import HOUR, NOW, span, write_traces
from whorl_core.__main__ import main

CODE = {"package.json": "{}", "app/api/users/[id]/route.ts": "export async function GET() {}"}
"""A repo with one route."""


@pytest.fixture
def ingest(git, write, tmp_path_factory, capsys):
    """
    Read spans into a repo.

    Parameters
    ----------
    git : object
        The repo.
    write : collections.abc.Callable
        Writes files in it.
    tmp_path_factory : pytest.TempPathFactory
        Makes the folder for the traces.
    capsys : pytest.CaptureFixture
        What is printed.

    Returns
    -------
    collections.abc.Callable
        Takes messages from `tracing.span`, and gives the lines that ``whorl ingest`` prints.
    """
    write(CODE)
    traces = tmp_path_factory.mktemp("traces") / "traces.jsonl"

    def read(*spans, options=()):
        """
        Run the command.

        Parameters
        ----------
        *spans : dict
            Messages from `tracing.span`.
        options : tuple of str, optional
            More words for the command.

        Returns
        -------
        list of str
            What it prints.
        """
        capsys.readouterr()
        assert main(["ingest", "otel", str(write_traces(traces, *spans)), "--repo", str(git.root), *options]) == 0
        return capsys.readouterr().out.splitlines()

    return read


SECRETS = {
    "url__path": "/api/users/zoe",
    "url__query": "mail=zoe@example.com",
    "url__full": "https://shop.example/api/users/zoe",
    "http__target": "/api/users/zoe?mail=zoe",
    "http__request__header__cookie": "zoe",
    "http__response__header__x": "zoe",
    "user_agent__original": "zoe",
    "client__address": "zoe",
    "enduser__id": "zoe",
    "exception__message": "zoe",
    "messaging__message__id": "zoe",
    "bullmq__job__id": "zoe",
    "db__query__parameter__0": "zoe",
    "db__response__returned_rows": "zoe",
}
"""Attributes that say something about a person, with one word to look for."""


def test_nothing_a_person_sent_is_kept(ingest, git):
    ingest(
        span("GET /api/users/zoe", "a", kind=2, http__request__method="GET", **SECRETS),
        span("GET /elsewhere/zoe", "b", kind=2, http__request__method="GET", **SECRETS | {"url__path": "/elsewhere/zoe"}),
        span("GET", "c", "a", kind=3, http__request__method="GET", server__address="mail.example", **SECRETS),
        span("q", "d", "a", kind=3, db__system="postgresql", db__statement="SELECT a FROM b WHERE c = 'zoe'", **SECRETS),
        span("q", "e", "a", kind=3, db__system="redis", db__statement='SET user:zoe "zoe"', **SECRETS),
        span("add", "f", "a", bullmq__queue__operation="add", bullmq__queue__name="mails", **SECRETS),
        span("mail 'zoe'", "g", "a", **SECRETS),
    )
    kept = [file.read_bytes() for file in (git.root / ".whorl" / "runtime").iterdir()]
    assert not any(b"zoe" in file for file in kept)
    db = sqlite3.connect(git.root / ".whorl" / "runtime" / "numbers.db")
    assert sorted(db.execute("SELECT kind, name FROM rt_things")) == [
        ("call", "mail.example"), ("code", "mail ?"), ("query", "SELECT b"), ("query", "SET"),
        ("request", ""), ("request", "/api/users/[id]"), ("send", "mails"),
    ]


def test_it_names_what_took_the_most_time(ingest):
    asked = {"kind": 2, "http__request__method": "GET", "http__route": "/api/users/[id]"}
    assert ingest(
        span("a", "a", ms=1200, **asked),
        span("a", "b", ms=1200, failed=True, **asked),
        span("q", "c", "a", kind=3, db__system="postgresql", db__statement="SELECT a FROM b"),
        span("tcp.connect", "d", "a", by="@opentelemetry/instrumentation-net"),
    )[:-1] == [
        "4 spans from 1 service, the newest from 2027-01-15 08:01 UTC",
        "  1 span of a library's own work, such as opening a connection, left out",
        "",
        "What took the most time:",
        "  shop answers GET /api/users/[id]: 2 times, 95% within 1.2 s, 1 failed",
        "  shop queries SELECT b: 1 time, 95% within 10 ms",
        "",
    ]


def test_reading_a_file_again_counts_nothing_twice_and_keeps_its_older_hours(ingest):
    first = [span("one", "a", start=NOW - 30 * HOUR), span("one", "b")]
    ingest(*first, options=["--hours", "48"])
    [line] = [line for line in ingest(*first, span("one", "c")) if "runs one" in line]
    assert "3 times" in line


def test_a_file_without_traces_changes_nothing(ingest, git, tmp_path, capsys):
    ingest(span("one", "a"))
    before = (git.root / ".whorl" / "runtime" / "numbers.db").read_bytes()
    (tmp_path / "x.json").write_text('{"resourceSpans": []}', encoding="utf-8")
    for file, said in (("x.json", "has no traces in it"), ("missing.json", "No such file")):
        assert main(["ingest", "otel", str(tmp_path / file), "--repo", str(git.root)]) == 1
        assert said in capsys.readouterr().err
    assert (git.root / ".whorl" / "runtime" / "numbers.db").read_bytes() == before


def test_the_numbers_stay_out_of_git_also_where_whorl_was_before(ingest, git):
    (git.root / ".whorl").mkdir()
    (git.root / ".whorl" / ".gitignore").write_text("graph.db*\n", encoding="utf-8")
    ingest(span("one", "a"))
    asked = ["git", "status", "--short", "-uall"]
    assert "runtime" not in subprocess.run(asked, cwd=git.root, capture_output=True, text=True, check=True).stdout
