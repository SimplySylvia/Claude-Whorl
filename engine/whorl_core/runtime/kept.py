"""Keep what was added up in ``.whorl/runtime/``, and read it back."""

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import NamedTuple

from ..own_folder import make_own_folder
from .spread import percentile
from .things import Thing


class Seen(NamedTuple):
    """
    A thing with its numbers.

    Attributes
    ----------
    thing : things.Thing
        The thing.
    count : int
        How often it was done.
    failed : int
        How often it failed.
    total_ms : float
        How long it took all in all.
    p50 : float
        How long it took at most in half of the times, in milliseconds.
    p95 : float
        The same for 95 in 100.
    slowest_ms : float
        The longest it took.
    """

    thing: Thing
    count: int
    failed: int
    total_ms: float
    p50: float
    p95: float
    slowest_ms: float


@contextlib.contextmanager
def runtime(folder):
    """
    Open the numbers. What is written is kept only when nothing goes wrong.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder. It is made when it isn't there.

    Yields
    ------
    sqlite3.Connection
        The store.

    Notes
    -----
    It is a file of its own, since ``graph.db`` is made again whenever Whorl changes and nothing in the code can bring these
    numbers back. Its folder keeps itself out of git, also in a repo whose ``.whorl/.gitignore`` is older than this.
    """
    own = make_own_folder(folder) / "runtime"
    own.mkdir(exist_ok=True)
    (own / ".gitignore").write_text("*\n", encoding="utf-8")
    db = sqlite3.connect(own / "numbers.db", timeout=60, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        for table in (Path(__file__).parent / "tables.sql").read_text(encoding="utf-8").split(";\n"):
            db.execute(table)
        yield db
        db.execute("COMMIT")
    finally:
        db.close()


def keep(db, name, source, totals):
    """
    Keep what one file adds up to.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, from `runtime`.
    name : str
        The file. What was kept of it before, for the same hours, is replaced, so reading it twice counts nothing twice.
    source : str
        Where such files come from.
    totals : total.Totals
        What it adds up to.
    """
    starts = totals.first_hour, totals.first // 1_000_000
    before = db.execute("SELECT first_hour, first_ms FROM rt_reads WHERE name = ?", (name,)).fetchone()
    first_hour, first_ms = map(min, starts, before or starts)
    db.execute("REPLACE INTO rt_reads VALUES (?, ?, ?, ?, ?)", (name, source, first_hour, first_ms, totals.last // 1_000_000))
    for table in ("rt_numbers", "rt_links"):
        db.execute(f"DELETE FROM {table} WHERE read = ? AND hour >= ?", (name, totals.first_hour))
    ids = {thing: thing.id() for thing, _ in totals.numbers}
    db.executemany("REPLACE INTO rt_things VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", ((there, *thing) for thing, there in ids.items()))
    db.executemany(
        "INSERT INTO rt_numbers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            (name, ids[thing], hour, there.count, there.failed, there.total_ms, there.slowest_ms, json.dumps(there.spread))
            for (thing, hour), there in totals.numbers.items()
        ),
    )
    db.executemany(
        "INSERT INTO rt_links VALUES (?, ?, ?, ?, ?)",
        ((name, ids[one], ids[other], hour, count) for (one, other, hour), count in totals.links.items() if one in ids),
    )
    db.execute("DELETE FROM rt_things WHERE id NOT IN (SELECT thing FROM rt_numbers)")


def seen(db, name=None):
    """
    List the things there are numbers for.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, from `runtime`.
    name : str, optional
        Only those of this file. By default, those of all.

    Returns
    -------
    list of Seen
        What took the most time all in all comes first.
    """
    added = {}
    rows = db.execute(
        "SELECT service, env, kind, how, t.name, detail, file, line, count, failed, total_ms, slowest_ms, spread"
        " FROM rt_numbers n JOIN rt_things t ON t.id = n.thing WHERE ? IS NULL OR read = ? ORDER BY t.id, read, hour",
        (name, name),
    )
    for row in rows:
        count, failed, total, slowest, spread = row[8:]
        so_far = added.setdefault(Thing(*row[:8]), [0, 0, 0.0, 0.0, {}])
        so_far[0], so_far[1], so_far[2], so_far[3] = so_far[0] + count, so_far[1] + failed, so_far[2] + total, max(so_far[3], slowest)
        for number, times in json.loads(spread).items():
            so_far[4][int(number)] = so_far[4].get(int(number), 0) + times
    found = []
    for thing, (count, failed, total, slowest, spread) in added.items():
        half, most = (min(percentile(spread, share), slowest) for share in (0.5, 0.95))
        found.append(Seen(thing, count, failed, total, half, most, slowest))
    return sorted(found, key=lambda one: (-one.total_ms, one.thing))
