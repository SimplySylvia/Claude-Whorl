"""Bring the map up to date with the files on disk."""

import hashlib
import sqlite3
from pathlib import Path
from typing import NamedTuple

from .. import facts as reading
from .. import join, layout
from ..join.calls import Calls
from ..join.modules import Modules
from ..join.recursion import circles
from ..join.settings import Settings
from ..own_folder import make_own_folder
from ..rules.registry import VERSION as LOOKING
from ..source.files import SETTINGS, language, map_files
from ..source.scan import Facts
from .words import make_tables, read_all
from .write import add_file, add_needs, remove_file, write_circles

FORM = 15
"""Raise this when the tables change."""

MADE_BY = f"{FORM}.{reading.VERSION}.{LOOKING}.{join.VERSION}.{layout.VERSION}"
"""What made a store. One made by anything else is thrown away, since the same code would give another map."""


class Update(NamedTuple):
    """
    What an update did.

    Attributes
    ----------
    db : sqlite3.Connection
        The store, open.
    read : int
        How many files had to be read.
    joined : int
        How many files had their calls followed again.
    """

    db: sqlite3.Connection
    read: int
    joined: int


def update(root, tell, place=None):
    """
    Bring the map of a repo up to date.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    tell : collections.abc.Callable
        Called with a line for the person when something slow is about to start.
    place : str or pathlib.Path, optional
        Where the store is. By default ``.whorl/graph.db`` in the repo.

    Returns
    -------
    Update
        The open store, and how much work it took.

    Notes
    -----
    A file's calls are followed again when the file changed, or when one they rest on changed, appeared or went. The result
    is always the same as a map made from nothing.
    """
    code, settings = map_files(root)
    db = _open(Path(place) if place else make_own_folder(root / ".whorl") / "graph.db")
    facts = Facts(root, code, tell)
    with db:
        db.execute("BEGIN IMMEDIATE")  # a hook and a command may both be here
        before = dict(db.execute("SELECT path, blob FROM files"))
        now = {**code, **settings}
        changed = {path for path in before.keys() | now.keys() if before.get(path) != now.get(path)}
        named = db.execute("SELECT 1 FROM meta WHERE key = 'graph_rev'").fetchone()
        if not changed and named:  # a new store gets its name even when there is no code
            return Update(db, 0, 0)
        paths = Settings({path: _text(root / path) for path in settings if SETTINGS.fullmatch(path.rpartition("/")[2])})
        same = db.execute("SELECT value FROM meta WHERE key = 'settings'").fetchone() == (paths.digest(),)
        stale = _stale(db, changed) & code.keys() if same else set(code)
        for path in changed | stale:
            remove_file(db, path)
        facts.read(sorted(stale))
        calls = Calls(facts, Modules(code, paths))
        for path in sorted(stale):
            leads, clue_leads, looked = calls.follow(path)
            needed = calls.needed(path)
            db.executemany("INSERT INTO depends VALUES (?, ?)", [(path, other) for other in looked])
            db.execute("INSERT INTO files VALUES (?, ?, ?, ?)", (path, code[path], language(path), int(facts[path]["broken"])))
            add_file(db, path, facts[path], leads, clue_leads)
            add_needs(db, path, facts[path], needed)
        kept = [(path, blob, "settings", 0) for path, blob in settings.items()]
        db.executemany("INSERT OR REPLACE INTO files VALUES (?, ?, ?, ?)", kept)
        texts = [(path, _text(root / path)) for path in settings if path in changed]
        db.executemany("INSERT INTO settings VALUES (?, ?)", texts)
        write_circles(db, circles)
        meta = [("graph_rev", _revision(now)), ("settings", paths.digest())]
        db.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", meta)
    return Update(db, facts.fresh, len(stale))


def _open(place):
    """
    Open the store, or start one.

    Parameters
    ----------
    place : pathlib.Path
        Where it is.

    Returns
    -------
    sqlite3.Connection
        The store, with the tables in it.
    """
    db = sqlite3.connect(place, timeout=60, isolation_level=None)
    try:
        made = db.execute("SELECT value FROM meta WHERE key = 'made_by'").fetchone()
    except sqlite3.DatabaseError:  # no tables yet, or not a store at all
        made = None
    if made == (MADE_BY,):
        make_tables(db)
        return db
    kept = read_all(db)
    db.close()
    place.unlink(missing_ok=True)
    db = sqlite3.connect(place, timeout=60, isolation_level=None)
    db.executescript("BEGIN;" + (Path(__file__).parent / "tables.sql").read_text(encoding="utf-8") + "COMMIT;")
    make_tables(db, kept)
    db.execute("INSERT INTO meta VALUES ('made_by', ?)", (MADE_BY,))
    return db


def _stale(db, changed):
    """
    List the files whose answers rest on a file that changed.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    changed : set of str
        The files that changed, appeared or went.

    Returns
    -------
    set of str
        Those files, and the changed ones themselves.
    """
    found = set(changed)
    for path in changed:
        found.update(file for (file,) in db.execute("SELECT file FROM depends WHERE path = ?", (path,)))
    return found


def _revision(files):
    """
    Name this exact map by what it is made from.

    Parameters
    ----------
    files : dict of str to str
        The hash git gives every file, by path.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    words = [MADE_BY, *(f"{blob} {path}" for path, blob in sorted(files.items()))]
    return hashlib.sha256("\0".join(words).encode("utf-8", "surrogateescape")).hexdigest()[:16]


def _text(path):
    """
    Read a settings file.

    Parameters
    ----------
    path : pathlib.Path
        The file.

    Returns
    -------
    str
        What it holds. Empty when it has gone.
    """
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
