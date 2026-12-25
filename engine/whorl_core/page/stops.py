"""Remember what the page was last given. A stop is one map it was given: the first when it was made, then one a change."""

import contextlib
import secrets
import sqlite3
from pathlib import Path
from typing import NamedTuple

MOST = 50
"""How many changes are kept for a page that was asleep. One that missed more loads itself again."""


class Stop(NamedTuple):
    """
    One map the page was given.

    Attributes
    ----------
    run : str
        Names the page. A new one means that an open page has to load itself again.
    number : int
        Which map it is. It goes up by one with each change.
    first : int
        The oldest map an open page can still catch up from.
    """

    run: str
    number: int
    first: int

    def next(self):
        """
        Get the stop after this one.

        Returns
        -------
        Stop
            The stop.
        """
        return Stop(self.run, self.number + 1, max(self.first, self.number + 1 - MOST))


@contextlib.contextmanager
def stops(view):
    """
    Open what is remembered, and keep every other process out until the page is written.

    Parameters
    ----------
    view : pathlib.Path
        The folder the page is in.

    Yields
    ------
    sqlite3.Connection
        The store. What is written in it is kept only when nothing goes wrong.
    """
    db = sqlite3.connect(view / "stops.db", timeout=60, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        for table in (Path(__file__).parent / "stops.sql").read_text(encoding="utf-8").split(";"):
            db.execute(table)
        yield db
        db.execute("COMMIT")
    finally:
        db.close()


def last_stop(db, about):
    """
    Get the stop the page is at.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, from `stops`.
    about : dict of str to str
        What makes a page another page: its viewer and its app.

    Returns
    -------
    Stop or None
        The stop, or None when there is no such page yet.
    """
    last = dict(db.execute("SELECT key, value FROM last"))
    if any(last.get(key) != value for key, value in about.items()):
        return None
    return Stop(last["run"], int(last["number"]), int(last["first"]))


def new_stop():
    """
    Start a page.

    Returns
    -------
    Stop
        Its first stop.
    """
    return Stop(secrets.token_hex(4), 1, 1)


def last_commit(view):
    """
    Get the commit the page shows.

    Parameters
    ----------
    view : pathlib.Path
        The folder the page is in.

    Returns
    -------
    str or None
        Its hash, or None when there is no page or it shows no commit.
    """
    if not (view / "stops.db").exists():
        return None
    with stops(view) as db:
        found = db.execute("SELECT value FROM last WHERE key = 'commit'").fetchone()
    return found[0] if found else None


def parts(db):
    """
    Get the hashes of the last map's parts.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, from `stops`.

    Returns
    -------
    dict of str to (dict of str to str)
        By kind and then by id.
    """
    found = {}
    for kind, name, value in db.execute("SELECT kind, id, hash FROM parts"):
        found.setdefault(kind, {})[name] = value
    return found


def remember(db, stop, about, commit, now):
    """
    Keep what the page was given.

    Parameters
    ----------
    db : sqlite3.Connection
        The store, from `stops`.
    stop : Stop
        The stop.
    about : dict of str to str
        As `last_stop` takes it.
    commit : str or None
        The commit's hash.
    now : dict of str to (dict of str to str)
        The hashes of the map's parts, as `parts` gives them.
    """
    db.executemany("INSERT OR REPLACE INTO last VALUES (?, ?)", [*stop._asdict().items(), *about.items(), ("commit", commit)])
    db.execute("DELETE FROM parts")
    rows = ((kind, name, value) for kind, named in now.items() for name, value in named.items())
    db.executemany("INSERT INTO parts VALUES (?, ?, ?)", rows)
