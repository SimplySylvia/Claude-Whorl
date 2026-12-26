"""Find the files that many files need, and that need many files themselves."""

from typing import NamedTuple

from ..entries.find import TESTS

FEWEST = 15
"""How many files are many, on each side, also in a repo where most files have few."""

USUAL = 0.95
"""The part of all files that has to have fewer."""


class Hub(NamedTuple):
    """
    A file in the middle of many others.

    Attributes
    ----------
    file : str
        The file.
    before : dict of str to int
        The files that import it, each with the line of its import.
    after : dict of str to int
        The files it imports, each with the line of its import.
    """

    file: str
    before: dict
    after: dict


def hubs(db):
    """
    List the hubs.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of Hub
        By file. Tests don't count on either side, and neither does a file that only passes on what others export.
    """
    before, after = {}, {}
    for file, to, line in db.execute("SELECT file, to_file, line FROM needs WHERE use != 'passes' ORDER BY file, number"):
        if not (TESTS.search(file) or TESTS.search(to)):
            before.setdefault(to, {}).setdefault(file, line)
            after.setdefault(file, {}).setdefault(to, line)
    files = sorted(before.keys() | after.keys())
    many = [max(FEWEST, _usual(side, files) + 1) for side in (before, after)]
    found = [Hub(file, before.get(file, {}), after.get(file, {})) for file in files]
    return [hub for hub in found if len(hub.before) >= many[0] and len(hub.after) >= many[1]]


def _usual(side, files):
    """
    Tell how many files most files have on one side.

    Parameters
    ----------
    side : dict of str to dict of str to int
        The files on that side, by file.
    files : list of str
        All files.

    Returns
    -------
    int
        What 95 of 100 files don't go over. 0 without files.
    """
    counts = sorted(len(side.get(file, ())) for file in files)
    return counts[int(len(counts) * USUAL)] if counts else 0
