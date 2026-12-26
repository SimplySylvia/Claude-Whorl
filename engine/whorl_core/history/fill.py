"""Walk back from the newest commit, map each one, and keep what turns one map into the next."""

import contextlib
import hashlib
import sqlite3
from collections import Counter
from pathlib import Path

from ..export.graph import build_graph
from ..platform.said import read_said
from ..rules.run import check
from ..rules.settings import read_settings
from ..store.update import update
from ..system.places import key_of, read_places
from .changes import EMPTY, Taken, change
from .commits import code_of, commits_back, compare
from .copy import check_out, hidden_copy
from .kept import Kept
from .moves import moved

MOST = 300
"""How many commits to go back."""


class Busy(Exception):
    """Another process is filling in the same history."""


def fill(root, most=MOST):
    """
    Bring what is kept of the past up to date.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    most : int, optional
        How many commits to go back.

    Yields
    ------
    done : int
        How many commits are dealt with. It is told after each one that had to be mapped, and once at the end.
    of : int
        How many there are.
    start : str
        As `kept.Kept.write_stops` takes it: ``filling`` until the end.

    Notes
    -----
    It can be stopped at any time. What was kept so far is there the next time.
    """
    kept = Kept(root, _made_by(root))
    with _alone(kept.folder), contextlib.ExitStack() as later:
        listed, start = commits_back(root, most)
        walk = _Walk(root, kept, later)
        stops = [walk.stop(commit) for commit in listed]
        if stops:
            if not kept.stops:  # an open page learns that there is more to come
                kept.write_stops(stops[:1], "filling")
            walk.start(stops[0])
        for at in range(1, len(stops)):
            newer, older = stops[at - 1], stops[at]
            known = kept.step(older["id"], newer["id"])
            older["after"] = newer["id"]
            if known:
                older |= {"same": True} if known.get("same") else {}
                walk.map = None
                continue
            if not walk.step(newer, older):
                stops, start = stops[:at], "no code"
                break
            if not older.get("same"):
                kept.write_stops(stops[: at + 1], "filling")
                yield at + 1, len(stops), "filling"
        start = start or "more"
        kept.write_stops(stops, start)
        kept.tidy()
    yield len(stops), len(stops), start


class _Walk:
    """
    The way back through the commits.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    kept : Kept
        Where the steps go.
    later : contextlib.ExitStack
        Takes the copy of the repo away in the end.

    Attributes
    ----------
    map : Taken or None
        The map of the last commit, when it was made on this walk.
    """

    def __init__(self, root, kept, later):
        self.root, self.kept, self.later = root, kept, later
        self.wanted, self.said = read_settings(root), read_said(root)
        self.places = {**kept.places, **(read_places(root) or {})}
        self.today = set(read_places(root) or ())
        self.map, self.copy, self.codes = None, None, {}

    def stop(self, commit):
        """
        Say what is known about a commit.

        Parameters
        ----------
        commit : commits.Commit
            The commit.

        Returns
        -------
        dict
            Its ``id``, ``title`` and ``at``, and what was kept about it.
        """
        about = {key: value for key, value in self.kept.stops.get(commit.id, {}).items() if key not in ("after", "same")}
        return {**about, "id": commit.id, "title": commit.title, "at": commit.at}

    def step(self, newer, older):
        """
        Make the step from a commit to the one before it, and keep it.

        Parameters
        ----------
        newer, older : dict
            The two, from `stop`. The newer one gets what it changed: ``files``, ``lines``, ``came`` and ``went``, how many findings
            it brought and took away, and ``moved``, the pictures that have another id before it. The older one gets ``open``,
            how many findings it has, or ``same`` when the maps are the same.

        Returns
        -------
        bool
            Whether there is something on the older map.
        """
        if self._code(newer["id"]) == self._code(older["id"]):
            newer.update(files=0, lines=0)
            if "open" in newer:
                older["open"] = newer["open"]
            older["same"] = True
            self.kept.write_step(older, None)
            return True
        before = self.map or self._make(newer["id"])
        after = self._make(older["id"])
        if not after:
            return False
        self.map = after
        files, lines, renamed = compare(self.root, older["id"], newer["id"])
        pairs = moved(after.pictures, before.pictures, renamed)
        came, went = _apart(before.findings, after.findings, renamed)
        newer.update(files=files, lines=lines, came=came, went=went, open=_levels(before.findings.values()))
        if pairs:
            newer["moved"] = pairs
        older["open"] = _levels(after.findings.values())
        self.kept.write_step(older, change(before, after))
        return True

    def start(self, newest):
        """
        Keep the whole map of the newest commit, unless the one that is kept is the same.

        Parameters
        ----------
        newest : dict
            The commit, from `stop`. It gets its ``open``.
        """
        whole = self.kept.stops.get(self.kept.whole)
        if whole and self._code(whole["id"]) == self._code(newest["id"]):
            newest["open"] = whole["open"]
            return
        self.map = self._make(newest["id"])
        newest["open"] = _levels(self.map.findings.values()) if self.map else {}
        if self.map:
            self.kept.write_whole(newest["id"], change(EMPTY, self.map))

    def _code(self, commit):
        """
        Name a commit by its code, asking git once.

        Parameters
        ----------
        commit : str
            Its hash.

        Returns
        -------
        str
            As `commits.code_of` gives it.
        """
        if commit not in self.codes:
            self.codes[commit] = code_of(self.root, commit)
        return self.codes[commit]

    def _make(self, commit):
        """
        Map a commit.

        Parameters
        ----------
        commit : str
            Its hash.

        Returns
        -------
        Taken or None
            The map, or None when there is nothing on it.
        """
        if not self.copy:
            self.copy = self.later.enter_context(hidden_copy(self.root, self.kept.folder / "copy.txt"))
            _copy_store(self.root / ".whorl" / "graph.db", self.copy.parent / "graph.db")
        check_out(self.copy, commit)
        db = update(self.copy, lambda line: None, self.copy.parent / "graph.db").db
        try:
            graph, findings = build_graph(db, self.copy, self.places, self.said), check(db, self.wanted)
        finally:
            db.close()
        for box in graph["nodes"]:
            if box["id"].startswith("system#") and key_of(box) not in self.places:
                self.places[key_of(box)] = (box["pos"]["x"], box["pos"]["y"])
        self.kept.places = {key: at for key, at in self.places.items() if key not in self.today}
        return Taken(graph, findings) if graph["graphs"] else None


def _apart(newer, older, renamed):
    """
    Count the findings that only one of two maps has.

    Parameters
    ----------
    newer, older : dict of str to dict
        The findings of both, by id.
    renamed : dict of str to str
        The older path of each renamed file. A finding that only moved with its file counts for neither.

    Returns
    -------
    came : dict of str to int
        How many of each severity only the newer one has.
    went : dict of str to int
        How many only the older one has.
    """
    came = [finding for id, finding in newer.items() if id not in older]
    went = [finding for id, finding in older.items() if id not in newer]
    for finding in list(came):
        file = finding["at"].rpartition(":")[0]
        same = [one for one in went if one["rule"] == finding["rule"] and one["at"].rpartition(":")[0] == renamed.get(file)]
        if same:
            came.remove(finding)
            went.remove(same[0])
    return _levels(came), _levels(went)


def _levels(findings):
    """
    Count findings by how serious they are.

    Parameters
    ----------
    findings : iterable of dict
        The findings.

    Returns
    -------
    dict of str to int
        How many there are, by severity. Those with none are left out.
    """
    return dict(sorted(Counter(finding["severity"] for finding in findings).items()))


def _made_by(root):
    """
    Name everything that a past map depends on beside its commit.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    str
        A hash of Whorl's own code and of the repo's settings for the rules.
    """
    here = Path(__file__).resolve().parents[1]
    code = [file.read_bytes().replace(b"\r\n", b"\n") for file in sorted(here.rglob("*.*")) if file.suffix in (".py", ".sql")]
    return hashlib.sha1(b"\0".join([*code, repr((read_settings(root), read_said(root))).encode()])).hexdigest()[:16]


def _copy_store(store, to):
    """
    Start from the map of today, so that the first commit isn't mapped from nothing.

    Parameters
    ----------
    store : pathlib.Path
        The store of the repo, which may not be there.
    to : pathlib.Path
        Where the copy goes.
    """
    if not store.exists():
        return
    with contextlib.closing(sqlite3.connect(store, timeout=60)) as db, contextlib.closing(sqlite3.connect(to)) as copy:
        db.backup(copy)


@contextlib.contextmanager
def _alone(folder):
    """
    Keep every other process out.

    Parameters
    ----------
    folder : pathlib.Path
        The folder with what is kept.

    Yields
    ------
    None
        While nobody else is there. The system lets go of it when the process ends in any way.

    Raises
    ------
    Busy
        When another one is there already.
    """
    db = sqlite3.connect(folder / "busy.db", timeout=0, isolation_level=None)
    try:
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as e:
            raise Busy(
                "another whorl is filling in this repo's history already, and the page shows each commit once it is mapped"
            ) from e
        yield
    finally:
        db.close()
