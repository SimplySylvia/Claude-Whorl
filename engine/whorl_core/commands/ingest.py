"""``whorl ingest``: read what the app did while it ran, from traces or from its database."""

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from ..export.make import NothingToMap, make_map
from ..packages import PackagesMissing
from ..page.write import write_view
from ..postgres.ask import NoAnswer, ask
from ..postgres.keep import cleaned, keep
from ..rules.dismissed import BadDismissal
from ..rules.settings import BadSettings
from ..runtime.measure import measured, percent
from ..runtime.otlp import NotTraces
from ..runtime.read import read_traces
from ..source.commits import describe
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import count, tell

ADDRESS = "WHORL_DATABASE_URL"
"""The environment variable that holds the address of the database, unless another is named."""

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
    parser = commands.add_parser("ingest", help="read how fast and how often the app does things, from traces or its database")
    parser.add_argument("source", choices=["otel", "postgres"], help="otel for a file of OpenTelemetry traces, postgres for a server")
    parser.add_argument("file", type=Path, nargs="?", help="for otel: the traces, as OTLP in JSON. It may be gzipped")
    parser.add_argument(
        "--address-in",
        metavar="NAME",
        default=ADDRESS,
        help=f"for postgres: the environment variable that holds the server's address (default: {ADDRESS}, or else what psql uses)",
    )
    parser.add_argument("--repo", default=".", help="any folder in the repo of the app (default: here)")
    parser.add_argument("--hours", type=_hours, default=24, help="how far back to go from the newest trace (default: 24)")
    parser.set_defaults(run=run, parser=parser)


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
    Bring the map up to date, read the source, keep the result and say what is in it.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made or the source can't be read, else 0.
    """
    if (args.source == "otel") != (args.file is not None):
        args.parser.error("otel needs a file" if args.source == "otel" else "postgres takes no file")
    try:
        return (_read_traces if args.source == "otel" else _read_database)(args, repo_root(args.repo))
    except (NotARepo, NothingToMap, BadSettings, BadDismissal, PackagesMissing, NotTraces, NoAnswer, OSError, sqlite3.Error) as e:
        tell(e)
        return 1


def _read_traces(args, root):
    """
    Add the traces up, and name what took the most time.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    int
        0.
    """
    db = update(root, tell).db
    try:
        totals, found = read_traces(root, db, args.file, args.hours)
    finally:
        db.close()
    folder, has_page = root / ".whorl", _draw_again(root)
    about = measured(folder)
    _print_read(totals, found)
    _print_most(found)
    _print_budgets(about)
    there, of = about["share"]["on_map"], about["share"]["of"]
    rest = f" The rest is named in {folder / 'ingest.log'}" if there < of else ""
    print(f"\n{percent(there, of)}% of it is on the map.{rest}")
    print(f"Only sums are kept, in {folder / 'runtime'}")
    print("The map shows them under Runtime." if has_page else "Open the map to see them: whorl open")
    return 0


def _read_database(args, root):
    """
    Ask the database, and name the queries that took the most time.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    int
        0.

    Raises
    ------
    postgres.ask.NoAnswer
        When no address is given, or the server says no.
    """
    address = os.environ.get(args.address_in, "")
    if not address and (args.address_in != ADDRESS or not (os.environ.get("PGHOST") or os.environ.get("PGSERVICE"))):
        raise NoAnswer(f"put the address of the server in the environment variable {args.address_in}, as postgresql://user:password@host/database")
    answer, folder = cleaned(ask(address)), root / ".whorl"
    keep(folder, answer)
    has_page = _draw_again(root)
    away, queries = measured(folder)["away"], answer["queries"]
    print(f"PostgreSQL {answer['version']}: {count(len(answer['tables']), 'table')} and {count(len(queries), 'query')}")
    if answer["no_queries"]:
        print("  It keeps no times of queries." + ("" if answer["no_queries"] == "missing" else f" It says: {answer['no_queries']}"))
        print("  For those it needs the extension pg_stat_statements.")
    if queries:
        print("\nWhat took the most time:")
    for one in queries[:MOST_THINGS]:
        print(f"  {_short(one['sql'])}: {count(one['calls'], 'time')}, {_time(one['total_ms'] / one['calls'])} on average")
        if one["way"]:
            print(f"    {one['way']}")
    if len(queries) > MOST_THINGS:
        print(f"  … and {len(queries) - MOST_THINGS} more")
    if away:
        print(f"\nNo code that Whorl found uses {count(len(away), 'table')}: {', '.join(away[:MOST_THINGS])}{' …' if len(away) > MOST_THINGS else ''}")
    print(f"\nNothing was changed there. What was read is kept without values, in {folder / 'runtime'}")
    print("The map shows it under Data." if has_page else "Open the map to see it: whorl open")
    return 0


def _draw_again(root):
    """
    Bring the map and its page up to date.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    bool
        Whether there is a page. One that is open shows the numbers by itself.
    """
    graph, findings = make_map(root, tell)
    folder = root / ".whorl"
    if not (folder / "view" / "index.html").exists():
        return False
    commit = graph["app"].get("commit")
    write_view(folder, graph, findings, commit=describe(root, commit) if commit else None)
    return True


def _short(sql):
    """
    Cut a query for one line.

    Parameters
    ----------
    sql : str
        The query.

    Returns
    -------
    str
        At most 100 characters.
    """
    return sql if len(sql) <= 100 else f"{sql[:99]}…"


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
    return f"{ms / 1000:.1f} s" if ms >= 1000 else f"{ms:.0f} ms" if ms >= 10 else f"{ms:.1f} ms" if ms >= 0.1 else "under 0.1 ms"
