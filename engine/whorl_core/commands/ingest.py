"""``whorl ingest``: read what the app did while it ran, from traces."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from ..export.make import NothingToMap, make_map
from ..packages import PackagesMissing
from ..page.write import write_view
from ..rules.dismissed import BadDismissal
from ..rules.settings import BadSettings
from ..runtime.measure import measured, percent
from ..runtime.otlp import NotTraces
from ..runtime.read import read_traces
from ..source.commits import describe
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import count, tell

MOST_THINGS = 10
"""How many things are named. The rest is counted."""

WORDS = {"request": "answers", "job": "does job", "send": "queues", "call": "asks", "query": "queries", "code": "runs"}
"""How each kind of thing is said."""


def add_command(commands):
    """
    Declare ``whorl ingest`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("ingest", help="read how fast and how often the app does things, from a file of traces")
    parser.add_argument("source", choices=["otel"], help="what wrote the file: otel for OpenTelemetry")
    parser.add_argument("file", type=Path, help="the traces, as OTLP in JSON. It may be gzipped")
    parser.add_argument("--repo", default=".", help="any folder in the repo of the app (default: here)")
    parser.add_argument("--hours", type=_hours, default=24, help="how far back to go from the newest trace (default: 24)")
    parser.set_defaults(run=run)


def _hours(text):
    """
    Read a number of hours.

    Parameters
    ----------
    text : str
        What was typed.

    Returns
    -------
    int
        The number, which is 1 or more.
    """
    hours = int(text)
    if hours < 1:
        raise ValueError
    return hours


def run(args):
    """
    Bring the map up to date, add the traces up, keep the result and name what took the most time.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made or the file can't be read, else 0.
    """
    try:
        root = repo_root(args.repo)
        db = update(root, tell).db
        try:
            totals, found = read_traces(root, db, args.file, args.hours)
        finally:
            db.close()
        graph, findings = make_map(root, tell)
        folder = root / ".whorl"
        page = folder / "view" / "index.html"
        if page.exists():  # a page that is open shows the numbers by itself
            commit = graph["app"].get("commit")
            write_view(folder, graph, findings, commit=describe(root, commit) if commit else None)
        about = measured(folder)
    except (NotARepo, NothingToMap, BadSettings, BadDismissal, PackagesMissing, NotTraces, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    _print_read(totals, found)
    _print_most(found)
    _print_budgets(about)
    there, of = about["share"]["on_map"], about["share"]["of"]
    rest = f" The rest is named in {folder / 'ingest.log'}" if there < of else ""
    print(f"\n{percent(there, of)}% of it is on the map.{rest}")
    print(f"Only sums are kept, in {folder / 'runtime'}")
    print("The map shows them under Runtime." if page.exists() else "Open the map to see them: whorl open")
    return 0


def _print_read(totals, found):
    """
    Say what was read and what was left out.

    Parameters
    ----------
    totals : runtime.total.Totals
        What the file adds up to.
    found : list of runtime.kept.Seen
        The things in it.
    """
    services = {one.thing.service for one in found}
    until = datetime.fromtimestamp(totals.last / 1e9, UTC)
    print(f"{count(totals.spans, 'span')} from {count(len(services), 'service')}, the newest from {until:%Y-%m-%d %H:%M} UTC")
    if totals.inside:
        print(f"  {count(totals.inside, 'span')} of a library's own work, such as opening a connection, left out")
    if totals.old:
        print(f"  {count(totals.old, 'span')} from before the hours asked for, left out")
    if totals.crowded:
        print(f"  {count(totals.crowded, 'span')} left out: there are too many different names, so they may hold values")


def _print_most(found):
    """
    Name the things that took the most time, one line each, and count the others.

    Parameters
    ----------
    found : list of runtime.kept.Seen
        The things, with what took the most time first.
    """
    if found:
        print("\nWhat took the most time:")
    for one in found[:MOST_THINGS]:
        thing = one.thing
        name = " ".join(part for part in (thing.how if thing.kind in ("request", "call") else "", thing.name) if part)
        name = f"{name} (no route known)" if thing.kind == "request" and not thing.name else name
        name = f"{name} {thing.detail}" if thing.detail and thing.kind != "query" else name
        failed = f", {one.failed} failed" if one.failed else ""
        print(f"  {thing.service} {WORDS[thing.kind]} {name}: {count(one.count, 'time')}, 95% within {_time(one.p95)}{failed}")
    if len(found) > MOST_THINGS:
        print(f"  … and {len(found) - MOST_THINGS} more")


def _print_budgets(about):
    """
    Name what takes longer than the team allows, and the budgets that are for nothing.

    Parameters
    ----------
    about : dict
        From `runtime.measure.measured`.
    """
    if about["missed"]:
        print("\nOver budget:")
    for name, took, limit in about["missed"][:MOST_THINGS]:
        print(f"  {name}: 95% within {_time(took)}, and the budget is {_time(limit)}")
    if len(about["missed"]) > MOST_THINGS:
        print(f"  … and {len(about['missed']) - MOST_THINGS} more")
    for name in about["unused"]:
        print(f'\nThe budget for "{name}" is for no route or job that Whorl found.')


def _time(ms):
    """
    Write a time.

    Parameters
    ----------
    ms : float
        The time in milliseconds.

    Returns
    -------
    str
        In milliseconds, or in seconds from one second on.
    """
    return f"{ms / 1000:.1f} s" if ms >= 1000 else f"{ms:.0f} ms" if ms >= 10 else f"{ms:.1f} ms"
