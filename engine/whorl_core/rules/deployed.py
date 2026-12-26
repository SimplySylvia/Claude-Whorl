"""What the rules about the platform have in common: which app runs where, and the lines of its code."""

from functools import lru_cache
from typing import NamedTuple

from ..platform.draw import box_of, draw_platforms
from ..platform.match import place_apps
from ..platform.said import said_in
from ..source.files import SAID
from ..system.apps import find_apps, named_in
from ..system.uses import find_uses, folders_of, settings_texts


class Deployed(NamedTuple):
    """
    A platform, for a rule to look at.

    Attributes
    ----------
    platform : platform.find.Platform
        Its parts and the wires between them.
    runs : dict of str to str
        The folder of the app that a part runs, by the part's address.
    names : dict of str to str
        What each app is called, by its folder.
    picture : dict
        Its picture.
    """

    platform: object
    runs: dict
    names: dict
    picture: dict

    def box(self, part):
        """
        Find the box of a part.

        Parameters
        ----------
        part : platform.parts.Part
            The part.

        Returns
        -------
        str
            Its id.
        """
        return box_of(self.picture, part)

    def reached(self, app, sort):
        """
        List the parts of a sort that an app is told about, or may use.

        Parameters
        ----------
        app : str
            The app's folder.
        sort : str
            The sort, in the words of `platform.sorts`.

        Returns
        -------
        list of tuple of (platform.parts.Part, platform.parts.Part)
            What runs the app, and what it reaches from there.
        """
        parts = {part.address: part for part in self.platform.parts}
        return [
            (parts[wire.start], parts[wire.end])
            for wire in self.platform.wires
            if self.runs.get(wire.start) == app and parts[wire.end].sort == sort
        ]


def deployed(db):
    """
    Find what the repo is deployed on.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    tuple of Deployed
        By folder. Empty for a repo without such files.
    """
    return _deployed(tuple(settings_texts(db).items()))


@lru_cache(maxsize=1)
def _deployed(texts):
    """
    Find the same once for all rules.

    Parameters
    ----------
    texts : tuple of tuple of (str, str)
        What each settings file holds, by path.

    Returns
    -------
    tuple of Deployed
        As `deployed` gives it.
    """
    texts = dict(texts)
    title = named_in(texts.get("package.json", ""))
    apps = find_apps(texts, title)
    placed = place_apps(texts, apps, title, said_in(texts.get(SAID, "")))
    pictures, names = draw_platforms(placed, {})[-len(placed) :], {app.folder: app.name or "the app" for app in apps}
    found = [
        Deployed(platform, {address: match.app for address, match in matches.items()}, names, picture)
        for (platform, matches), picture in zip(placed, pictures, strict=True)
    ]
    return tuple(sorted(found, key=lambda one: (one.platform.folder, one.platform.by)))


def uses_of(db):
    """
    Find what each app reaches. It takes seconds in a large repo, so a rule asks for it when the platform alone looks wrong.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to system.uses.Uses
        By the app's folder.
    """
    texts = settings_texts(db)
    return find_uses(db, folders_of(texts, find_apps(texts, named_in(texts.get("package.json", "")))), texts)


def first_call(db, nodes, package, names=()):
    """
    Find where an app uses a package.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    nodes : set of str
        The functions the app can run, from `system.uses.find_uses`.
    package : re.Pattern
        What the package is called.
    names : tuple of str, optional
        The calls to prefer, by the last part of their name, the best first.

    Returns
    -------
    tuple of (str, str, int, str, str) or None
        The function, its file, the line, the call as it is written and the package. The first in the order of the files.
    """
    rows = db.execute(
        "SELECT caller, file, line, calls.name, to_name FROM calls JOIN nodes ON nodes.id = caller WHERE leads = 'package'"
    )
    rank = {name: at for at, name in enumerate(names)}
    found = [row for row in rows if row[0] in nodes and package.fullmatch(row[4])]
    return min(found, key=lambda row: (rank.get(row[3].rpartition(".")[2], len(rank)), row[1], row[2], row[3]), default=None)
