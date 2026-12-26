"""Make a repo's whole map: bring the store up to date, draw it, run the rules and write the files."""

import sqlite3

from ..rules.dismissed import read_dismissed
from ..rules.run import check
from ..rules.settings import read_settings
from ..runtime.budgets import read_budgets
from ..runtime.measure import measure
from ..store.update import update
from .graph import build_graph
from .words import add_words
from .write import write_map


class NothingToMap(Exception):
    """The repo has no code that Whorl can read."""


def make_map(root, tell):
    """
    Map a repo as it is on disk now, and write graph.json and findings.json.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    tell : collections.abc.Callable
        Called with a line for the person when something slow is about to start.

    Returns
    -------
    dict
        What graph.json holds.
    dict
        What findings.json holds.

    Raises
    ------
    NothingToMap
        When there would be nothing on the map. The files are left as they were.
    """
    wanted, dismissed, budgets = read_settings(root), read_dismissed(root), read_budgets(root)
    db = update(root, tell).db
    try:
        graph, findings = build_graph(db, root), check(db, wanted, dismissed)
        add_words(db, graph, findings)
        if not graph["graphs"]:
            raise NothingToMap("there is no TypeScript or Python code here to map")
        write_map(root / ".whorl", graph, findings)
        try:
            measure(root / ".whorl", db, graph, budgets)
        except (OSError, sqlite3.Error) as e:  # the map is right without them
            tell(f"the numbers from the traces can't be read, so the map shows none: {e}")
    finally:
        db.close()
    return graph, findings
