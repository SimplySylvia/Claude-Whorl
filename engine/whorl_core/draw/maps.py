"""Make the maps of the two commits that a picture compares."""

import contextlib
import sqlite3
import tempfile
from pathlib import Path
from typing import NamedTuple

from ..export.graph import build_graph
from ..history.changes import Taken
from ..history.commits import compare
from ..history.copy import check_out, copy_store, hidden_copy
from ..history.moves import moved
from ..platform.find import platforms
from ..platform.lost import lost
from ..platform.said import read_said
from ..rules.run import check
from ..rules.settings import read_settings
from ..runtime.budgets import read_budgets
from ..runtime.measure import numbers_for
from ..source.files import NotARepo, ask_git
from ..store.update import update
from ..system.uses import settings_texts


class Maps(NamedTuple):
    """
    The map of a branch, and of the commit it started from.

    Attributes
    ----------
    before, after : history.changes.Taken
        The maps.
    base, head : str
        The commits.
    moved : dict of str to str
        The id that a picture has in the older map, by its id in the newer one, when they differ.
    lost : list of platform.lost.Lost
        The databases, buckets and queues that the change would delete or make anew.
    numbers : tuple of (dict, dict) or None
        The older map with what production says about it, as graph.json's schema has ``runtime``. None when nobody asked, or there
        are no numbers.
    """

    before: Taken
    after: Taken
    base: str
    head: str
    moved: dict
    lost: list
    numbers: tuple = None


def two_maps(root, ref, measured=False):
    """
    Map the newest commit, and the one where it parted from another branch.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    ref : str
        The other branch, or any commit.
    measured : bool, optional
        Whether to look up production's numbers for the older one.

    Returns
    -------
    Maps
        Both maps. They depend on the two commits alone, so what isn't committed yet isn't on them.

    Raises
    ------
    source.files.NotARepo
        When git doesn't know the name, or the two have nothing in common.
    """
    head = ask_git(root, "rev-parse", "--verify", "HEAD^{commit}").strip()
    try:
        base = ask_git(root, "merge-base", "--end-of-options", f"{ref}^{{commit}}", "HEAD").strip()
    except NotARepo:
        raise NotARepo(f"no commit that “{ref}” and this branch share. Is it the branch that this one goes into?") from None
    wanted, said, taken, runs_on = read_settings(root), read_said(root), [], []
    numbers = None
    with tempfile.TemporaryDirectory(prefix="whorl-draw-", ignore_cleanup_errors=True) as notes:
        with hidden_copy(root, Path(notes) / "copy.txt") as copy:
            store = copy.parent / "graph.db"
            copy_store(root / ".whorl" / "graph.db", store)
            for commit in (head, base):  # the newer one is nearer to what the store has
                check_out(copy, commit)
                with contextlib.closing(update(copy, lambda line: None, store).db) as db:
                    graph = build_graph(db, copy, {}, said)
                    taken.append(Taken(graph, check(db, wanted)))
                    if measured and commit == base:
                        numbers = _numbers(root, db, graph)
                    runs_on.append(platforms(settings_texts(db)))
    after, before = taken
    renamed = compare(root, base, head)[2]
    return Maps(before, after, base, head, moved(before.pictures, after.pictures, renamed), lost(*reversed(runs_on)), numbers)


def _numbers(root, db, graph):
    """
    Look up what production says about a map.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    db : sqlite3.Connection
        The store of the commit.
    graph : dict
        Its map.

    Returns
    -------
    tuple of (dict, dict) or None
        As `Maps` has them. None as well when they can't be read: the picture is right without them.
    """
    try:
        said = numbers_for(root / ".whorl", db, graph, read_budgets(root))
    except (OSError, sqlite3.Error):
        return None
    return (graph, said["runtime"]) if said else None
