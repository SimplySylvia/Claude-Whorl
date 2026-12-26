"""Work out which router is put on which, and so the full path of a route."""

import re

from .paths import joined
from .texts import Meanings

CODE = re.compile(r"\$\{([\w.]+)\}")
"""A part of a path that a name stands for."""

DEEPEST = 10
"""How many routers may be put on one another. Only those that go round in a circle need more."""


class Mounts:
    """
    The routers of a repo.

    A router is known by its file and its name there.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        What `routers.look_at_routers` and `runs.look_at_values` noted in every file, by what it is.
    """

    def __init__(self, noted):
        self.meanings = Meanings(noted)
        self.bases, self.given_back, self.parameters = {}, {}, {}
        for clue in noted.get("router", ()):
            router = clue.file, clue.data["on"]
            self.bases[router] = self._read(clue.file, clue.data.get("base", ""))
            if clue.data.get("returned"):
                self.given_back[clue.node] = router
            if "given" in clue.data:
                self.parameters[clue.node, clue.data["given"]] = router
        self.makers = {(clue.file, clue.data["variable"]): clue.leads[0] for clue in noted.get("maker", ())}
        self.above = {}
        for clue in noted.get("mount", ()):
            on, leads = self.split(clue)
            for lead in leads:
                self._put(self._router(lead), on, self._read(clue.file, clue.data["path"]), clue.data.get("instead", False))
        for clue in noted.get("pass", ()):
            self._put(self.parameters.get((clue.leads[0][1], clue.data["place"])), (clue.file, clue.data["on"]), "")

    def _read(self, file, path):
        """
        Put in what the names in a path stand for.

        Parameters
        ----------
        file : str
            The file it is in.
        path : str
            The path, such as ``${settings.API}/users``.

        Returns
        -------
        str
            The path. A name stays when no constant is known for it, and in TypeScript, where it is shown as it is written.
        """
        if not file.endswith(".py"):
            return path
        return CODE.sub(lambda found: self.meanings.known.get((file, found[1]), found[0]), path)

    def _put(self, router, on, path, instead=False):
        """
        Remember that a router is put on another.

        Parameters
        ----------
        router, on : tuple of (str, str) or None
            The two. Nothing is remembered when either isn't known.
        path : str
            The path it is put at.
        instead : bool, optional
            Whether that takes the place of the router's own.
        """
        if router and on and router != on:
            self.above.setdefault(router, set()).add((on, path, instead))

    def _router(self, lead):
        """
        Find the router that a name stands for.

        Parameters
        ----------
        lead : list
            Where the name leads, as `rules.clues.Kept` says.

        Returns
        -------
        tuple of (str, str) or None
            The router. For a function, the one it gives back.
        """
        kind, node, file, name = lead
        if kind == "function":
            return self.given_back.get(node)
        if (file, name) in self.bases:
            return file, name
        maker = self.makers.get((file, name))
        return self.given_back.get(maker[1]) if maker else None

    def split(self, clue):
        """
        Tell the router that a clue is about from the rest of its names.

        Parameters
        ----------
        clue : rules.clues.Kept
            A route or a mount.

        Returns
        -------
        on : tuple of (str, str) or None
            The router. None when the name turns out to be something else.
        leads : list of list
            Where the other names lead.
        """
        if "on" in clue.data:
            return (clue.file, clue.data["on"]), clue.leads
        return self._router(clue.leads[0]), clue.leads[1:]

    def paths(self, router, path, seen=()):
        """
        List the full paths of something on a router.

        Parameters
        ----------
        router : tuple of (str, str)
            The router.
        path : str
            The path there.
        seen : tuple of tuple, optional
            The routers that led here, since some are put on one another in a circle.

        Returns
        -------
        list of str
            The paths, sorted. One, unless the router is put in several places.
        """
        if router in seen or len(seen) > DEEPEST:
            return []
        here, path = path, joined(self.bases.get(router, ""), path)
        found = {
            whole
            for on, start, instead in self.above.get(router, ())
            for whole in self.paths(on, joined(start, here if instead else path), (*seen, router))
        }
        return sorted(found) or [path]
