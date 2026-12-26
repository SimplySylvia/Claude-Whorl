"""``whorl ingest postgres``: what a server says about tables and queries, on the Data view, without a value and without a change."""

import json
import os
import subprocess
import sys

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load
from whorl_core.postgres.ask import NoAnswer, ask
from whorl_core.postgres.ways import way
from whorl_core.runtime.measure import measured, with_runtime

SERVER = os.environ.get("WHORL_TEST_POSTGRES", "")
"""The address of a server that a test may make a database in. CI starts one. Without it, those tests are skipped."""

CODE = {
    "package.json": "{}",
    "src/orders.ts": """
import { Pool } from "pg"
const pool = new Pool()
export const one = (id: string) => pool.query("SELECT * FROM orders WHERE id = $1", [id])
export const late = () => pool.query(`UPDATE orders SET late = true WHERE made_at < now() - interval '3 days'`)
export const first = () => pool.query("SELECT name FROM people")
export const again = () => pool.query("SELECT name FROM people")
""",
}
"""An app with two tables. Two places send the same query."""


def scan(table, kind="Seq Scan", **more):
    """
    Write a plan with one step.

    Parameters
    ----------
    table : str
        The table it reads.
    kind : str, optional
        How.
    **more : object
        More about the step.

    Returns
    -------
    list of dict
        As ``EXPLAIN`` with ``FORMAT JSON`` has it.
    """
    return [{"Plan": {"Node Type": "Limit", "Plans": [{"Node Type": kind, "Relation Name": table, "Filter": "(owner = 'zoe')", **more}]}}]


def asked(sql, calls, total, plans=None):
    """
    Write what the server says about a query.

    Parameters
    ----------
    sql : str
        The query.
    calls : int
        How often it ran.
    total : float
        How long that took.
    plans : list of dict, optional
        How it would be done.

    Returns
    -------
    dict
        As `ask.sql` has it.
    """
    return {"sql": sql, "calls": calls, "total_ms": total, "slowest_ms": total / 2, "way": plans}


SAID = {
    "version": "16.4 (Debian 16.4-1)",
    "now": "2026-01-02T03:04:05+00:00",
    "since": "2026-01-01T00:00:00+00:00",
    "no_queries": "",
    "tables": [
        {
            "schema": "public", "name": "orders", "rows": 1200, "read_whole": 7, "read_by_index": 1,
            "columns": [["id", "integer", False], ["owner", "text", True]],
            "indexes": [
                {"kind": "primary key", "how": "btree", "columns": ["id"], "part": False, "valid": True, "used": 1},
                {"kind": "index", "how": "gin", "columns": ["(owner = 'zoe'::text)"], "part": True, "valid": True, "used": 0},
            ],
        },
        {"schema": "public", "name": "people", "rows": 0, "read_whole": 0, "read_by_index": 0, "columns": [], "indexes": []},
        {"schema": "old", "name": "orders", "rows": 0, "read_whole": 0, "read_by_index": 0, "columns": [], "indexes": []},
    ],
    "queries": [
        asked("SELECT * FROM orders WHERE id = $1", 40, 80.0, scan("orders", "Index Scan", **{"Index Name": "orders_pkey"})),
        asked("SELECT * FROM orders WHERE owner = 'zoe'", 1, 9.0, scan("orders")),
        asked("SELECT * FROM orders WHERE owner = 'zoe''s'", 3, 1.0, scan("orders")),
        asked("SELECT name FROM people", 2, 200.0),
    ],
}  # fmt: skip
"""What a server says, with the word zoe where a value can be."""


@pytest.fixture
def server(tmp_path, monkeypatch):
    """
    Put a psql in the way that answers by itself.

    Parameters
    ----------
    tmp_path : pathlib.Path
        A folder pytest makes for the test.
    monkeypatch : pytest.MonkeyPatch
        Changes the environment for the test.

    Returns
    -------
    collections.abc.Callable
        Takes what it says, and how it ends. Gives the file where it notes how it was started.
    """

    def run(said, ends=0):
        """
        Make the program.

        Parameters
        ----------
        said : str
            What it prints.
        ends : int, optional
            How it ends. Anything but 0 is a failure, and it prints to the error stream.

        Returns
        -------
        pathlib.Path
            Its notes: its words, its environment and what it is asked, as JSON.
        """
        folder, notes = tmp_path / "programs", tmp_path / "notes.json"
        folder.mkdir(exist_ok=True)
        (folder / "said").write_text(said)
        program = folder / "psql"
        program.write_text(
            f"#!{sys.executable}\nimport json, os, sys\n"
            f"json.dump([sys.argv, dict(os.environ), sys.stdin.read()], open({str(notes)!r}, 'w'))\n"
            f"print(open({str(folder / 'said')!r}).read(), file=sys.stderr if {ends} else sys.stdout)\nsys.exit({ends})\n"
        )
        program.chmod(0o755)
        monkeypatch.setenv("PATH", str(folder), prepend=os.pathsep)
        return notes

    for name in ("PGHOST", "PGSERVICE", "WHORL_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    return run


@pytest.fixture
def ingest(git, write, capsys, monkeypatch):
    """
    Ask a server about an app.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.
    capsys : pytest.CaptureFixture
        What is printed.
    monkeypatch : pytest.MonkeyPatch
        Changes the environment for the test.

    Returns
    -------
    collections.abc.Callable
        Takes the address of the server. Gives how the command ended, and what it printed.
    """
    write(CODE)

    def run(address="postgresql://zoe:pass%20word@db.example:6432/shop?sslmode=require&schema=public"):
        """
        Run the command.

        Parameters
        ----------
        address : str, optional
            The address.

        Returns
        -------
        tuple of (int, str)
            How it ended, and what it printed.
        """
        monkeypatch.setenv("WHORL_DATABASE_URL", address)
        capsys.readouterr()
        ended = main(["ingest", "postgres", "--repo", str(git.root)])
        printed = capsys.readouterr()
        return ended, printed.out + printed.err

    return run


def test_the_address_reaches_psql_where_nobody_else_can_read_it(server):
    notes = server(json.dumps(SAID))
    ask("postgresql://zoe:pass%20word@db.example:6432/shop?sslmode=require&schema=public")
    words, settings, questions = json.loads(notes.read_text())
    assert not [word for word in words if "zoe" in word or "pass word" in word or "pass%20" in word or "db.example" in word]
    told = {name: settings.get(name) for name in ("PGHOST", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE", "PGSSLMODE")}
    assert list(told.values()) == ["db.example", "6432", "zoe", "pass word", "shop", "require"]
    assert "BEGIN TRANSACTION READ ONLY;" in questions and questions.rstrip().endswith("ROLLBACK;")


@pytest.mark.parametrize("address", ["mysql://zoe:pass@h/x", "postgresql://zoe:pass@h:port/x", "zoe"])
def test_a_wrong_address_is_not_repeated(server, address):
    server("{}")
    with pytest.raises(NoAnswer) as told:
        ask(address)
    assert "zoe" not in str(told.value)


def test_no_value_is_kept(server, ingest, git):
    server(json.dumps(SAID))
    ended, printed = ingest()
    assert ended == 0
    assert "zoe" not in printed
    kept = [path for path in (git.root / ".whorl" / "runtime").iterdir() if path.is_file()]
    assert {"postgres.json", "measured.json"} <= {path.name for path in kept}
    assert not [path.name for path in kept if b"zoe" in path.read_bytes() or b"db.example" in path.read_bytes()]


def test_the_data_view_gets_what_the_server_said(server, ingest, git):
    server(json.dumps(SAID))
    _, printed = ingest()
    assert "PostgreSQL 16.4: 3 tables and 3 queries" in printed
    assert "SELECT name FROM people: 2 times, 100 ms on average" in printed
    assert "No code that Whorl found uses 1 table: old.orders" in printed
    folder = git.root / ".whorl"
    graph, _, checked = load(folder)
    assert [problems for _, problems in checked] == [[], []]
    assert "runtime" not in graph
    shown = with_runtime(folder, graph)
    (folder / "graph.json").write_text(json.dumps(shown))
    assert [problems for _, problems in load(folder)[2]] == [[], []]
    runtime = shown["runtime"]
    assert (runtime["source"], runtime["db_source"]) == ("PostgreSQL", "PostgreSQL 16.4 · since 2026-01-01")
    orders = runtime["db_schema"][0]
    assert orders["columns"] == ["id integer", "owner text or null"]
    assert orders["indexes"] == ["primary key (id), used once", "gin index ((owner = ?)) for some rows, used never"]
    assert orders["note"] == "About 1,200 rows. Read without an index 7 times, and with one once."
    people, by_id, by_owner = runtime["db_queries"]
    assert "from" not in people  # two places send it, so neither gets it
    assert by_id["from"].startswith("fn-") and by_id["plan"] == "finds orders by the index orders_pkey"
    assert (by_owner["calls"], by_owner["mean_ms"], by_owner["slowest_ms"]) == ("4 times", 2.5, 4.5)
    assert by_owner["plan"] == "goes through orders without an index (about 1,200 rows)"
    assert [source["counts"] for source in shown["integrations"]] == ["2 of 3 tables on the map · 3 queries"]
    assert measured(folder)["away"] == ["old.orders"]


def test_a_server_without_times_of_queries_still_shows_its_tables(server, ingest, git):
    server(json.dumps({**SAID, "queries": [], "since": None, "no_queries": "missing"}))
    ended, printed = ingest()
    assert ended == 0
    assert "It keeps no times of queries." in printed and "pg_stat_statements" in printed
    assert len(measured(git.root / ".whorl")["runtime"]["db_schema"]) == 2


def test_a_server_that_says_no_changes_nothing(server, ingest, git):
    server("psql: error: password authentication failed", ends=2)
    ended, printed = ingest()
    assert (ended, printed.strip()) == (1, "whorl: psql: error: password authentication failed")
    assert not (git.root / ".whorl" / "runtime" / "postgres.json").exists()
    ended, printed = ingest("")
    assert ended == 1 and "WHORL_DATABASE_URL" in printed


def test_a_long_plan_is_cut():
    plans = [{"Plan": {"Node Type": "Append", "Plans": [scan(f"t{at}")[0]["Plan"] for at in range(8)]}}]
    assert way(plans, {}).endswith(" · goes through t5 without an index · and 2 more steps")
    assert way(None, {}) == ""


@pytest.mark.skipif(not SERVER, reason="WHORL_TEST_POSTGRES names no server")
def test_a_real_server_is_asked_and_left_as_it_was(ingest, git):
    def tell(database, *statements):
        """
        Run some SQL.

        Parameters
        ----------
        database : str
            Where.
        *statements : str
            The SQL.

        Returns
        -------
        str
            What it gives.
        """
        words = ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1", SERVER.rpartition("/")[0] + "/" + database]
        return subprocess.run([*words, *(f"-c{one}" for one in statements)], check=True, capture_output=True, text=True).stdout

    tell("postgres", "DROP DATABASE IF EXISTS whorl_test", "CREATE DATABASE whorl_test")
    try:
        tell(
            "whorl_test",
            "CREATE EXTENSION pg_stat_statements",
            "CREATE TABLE orders (id int PRIMARY KEY, owner text, made_at timestamptz, late bool)",
            "CREATE INDEX ON orders (made_at) WHERE owner <> 'zoe'",
            "CREATE TABLE people (name text)",
            "INSERT INTO orders SELECT n, 'zoe' FROM generate_series(1, 500) n",
            "ANALYZE orders",
            "SELECT * FROM orders WHERE id = 7",
            "UPDATE orders SET late = true WHERE made_at < now() - interval '3 days'",
        )
        before = tell("whorl_test", "SELECT count(*), max(xmin::text::bigint), pg_relation_filenode('orders') FROM orders")
        ended, printed = ingest(SERVER.rpartition("/")[0] + "/whorl_test")
        assert ended == 0, printed
        assert tell("whorl_test", "SELECT count(*), max(xmin::text::bigint), pg_relation_filenode('orders') FROM orders") == before
    finally:
        tell("postgres", "DROP DATABASE whorl_test")
    runtime = measured(git.root / ".whorl")["runtime"]
    assert "zoe" not in json.dumps(runtime)
    orders = runtime["db_schema"][0]
    assert orders["columns"] == ["id integer", "owner text or null", "made_at timestamp with time zone or null", "late boolean or null"]
    assert [index.partition(",")[0] for index in orders["indexes"]] == ["primary key (id)", "index (made_at) for some rows"]
    assert orders["note"].startswith("About 500 rows.")
    queries = {query["sql"]: query for query in runtime["db_queries"]}
    by_id, update = queries["SELECT * FROM orders WHERE id = ?"], next(one for sql, one in queries.items() if sql.startswith("UPDATE"))
    assert by_id["from"].startswith("fn-") and update["from"].startswith("fn-")
    assert "orders" in by_id.get("plan", "orders") and by_id["calls"] == "once"
