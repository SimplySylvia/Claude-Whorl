"""Work out which router is put on which, and so the full path of a route."""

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
        self.bases, self.given_back, self.parameters = {}, {}, {}
        for clue in noted.get("router", ()):
            router = clue.file, clue.data["on"]
            self.bases[router] = clue.data.get("base", "")
            if clue.data.get("returned"):
                self.given_back[clue.node] = router
            if "given" in clue.data:
                self.parameters[clue.node, clue.data["given"]] = router
        self.makers = {(clue.file, clue.data["variable"]): clue.leads[0] for clue in noted.get("maker", ())}
        self.above = {}
        for clue in noted.get("mount", ()):
            on, leads = self.split(clue)
            for lead in leads:
                self._put(self._router(lead), on, clue.data["path"])
        for clue in noted.get("pass", ()):
            self._put(self.parameters.get((clue.leads[0][1], clue.data["place"])), (clue.file, clue.data["on"]), "")

    def _put(self, router, on, path):
        """
        Remember that a router is put on another.

        Parameters
        ----------
        router, on : tuple of (str, str) or None
            The two. Nothing is remembered when either isn't known.
        path : str
            The path it is put at.
        """
        if router and on and router != on:
            self.above.setdefault(router, set()).add((on, path))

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
        path = _joined(self.bases.get(router, ""), path)
        if router in seen or len(seen) > DEEPEST:
            return []
        found = {
            whole
            for on, start in self.above.get(router, ())
            for whole in self.paths(on, _joined(start, path), (*seen, router))
        }
        return sorted(found) or [path]


def _joined(start, path):
    """
    Put a path behind another.

    Parameters
    ----------
    start, path : str
        The two.

    Returns
    -------
    str
        The whole, with one ``/`` between the parts and none at the end.
    """
    return "/" + "/".join(part.strip("/") for part in (start, path) if part.strip("/"))
