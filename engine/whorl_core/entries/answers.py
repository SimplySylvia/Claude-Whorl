"""Find the route that answers when code asks for a web address."""

import re
from collections import Counter

from .asks import HOLE
from .texts import Meanings

SETTING = re.compile(r"^\$\{\w+\}(?=\w)")
"""A setting right in front of a part."""

PARAMETER = re.compile(r":[\w]+(\{.*\})?\??|\[\w+\]|\{\w+(:\w+)?\}|<(\w+:)?\w+>")
"""How the frameworks write one part of a path that stands for many."""

ELSEWHERE = re.compile(r"\w+://[^/]*[.*]")
"""The start of an address on the internet, or of one that isn't known.

One with no dot, such as ``http://api:8000``, is another part of the same app.
"""

REST = re.compile(r"\[\[?\.\.\..*\]|\*.*|\{\*.*\}|\(\.\*\)")
"""How they write that any parts may follow."""


class Routes:
    """
    The routes of a repo, to look one up by an address.

    Parameters
    ----------
    found : list of find.Entry
        Where work enters.
    packages : list of str
        The folder of every package, to tell apps apart.
    """

    def __init__(self, found, packages):
        self.packages, self.by_next = sorted(packages, key=len, reverse=True), {}
        routes, self.all = [entry for entry in found if entry.kind == "route"], []
        self.start = _shared_start([_parts(entry.path) for entry in routes])
        for entry in routes:
            parts = _parts(entry.path)
            self.all.append((entry, parts))
            # Most routes share their start, so the part after it tells them apart soonest.
            after = parts[len(self.start) : len(self.start) + 1]
            self.by_next.setdefault(after[0] if after and _is_plain(after[0]) else HOLE, []).append((entry, parts))

    def answer(self, file, method, path, whole):
        """
        Find what answers.

        Parameters
        ----------
        file : str
            The file that asks.
        method : str or None
            The web method, when it is known.
        path : str
            The path, with `HOLE` for each part that isn't known.
        whole : bool
            Whether nothing stands before it. Then a client may put the start there that most routes share.

        Returns
        -------
        list of find.Entry
            The route, or several when the method isn't known. Empty when none fits, or when two apps have one that does and the
            code doesn't say which is meant.
        """
        for skipped in [0, *(range(len(self.start), 0, -1) if whole else ())]:
            fits, parts = {}, [*self.start[:skipped], *_parts(path)]
            after = parts[len(self.start) : len(self.start) + 1]
            near = self.by_next.get(after[0], ()) if after and after[0] != HOLE else ()
            for entry, theirs in [*near, *self.by_next.get(HOLE, ())]:
                rank = _fit(parts, theirs) if method is None or entry.method in (method, "ANY") else None
                if rank and rank[-1] == 0 and self.home(entry.file) != self.home(file):
                    continue  # what takes any path in another app is mostly not what is meant
                if rank is not None and (not skipped or rank[skipped : skipped + 1] == (2,)):
                    fits.setdefault(rank, []).append(entry)
            best = fits[max(fits)] if fits else []
            if len({self.home(entry.file) for entry in best}) > 1:
                best = [entry for entry in best if self.home(entry.file) == self.home(file)]
            if skipped and self._starts(_parts(path), method) > 1:
                return []
            if best and len({entry.path for entry in best}) == 1:
                return best
        return []

    def home(self, file):
        """
        Name the package a file is in.

        Parameters
        ----------
        file : str
            The file.

        Returns
        -------
        str
            The package's folder.
        """
        return next((folder for folder in self.packages if file.startswith(folder)), "")

    def _starts(self, parts, method):
        """
        Count what may stand before an address, since any of it may be meant when the start is left out.

        Parameters
        ----------
        parts : list of str
            The address.
        method : str or None
            The web method, when it is known.

        Returns
        -------
        int
            How many starts there are for which a route fits, without those that have a part that takes any text.
        """
        fits = [theirs for entry, theirs in self.all if method is None or entry.method in (method, "ANY")]
        cuts = [(tuple(theirs[: -len(parts)]), theirs[-len(parts) :]) for theirs in fits if len(theirs) >= len(parts)]
        return len({start for start, end in cuts if end[0] == parts[0] and _fit(parts, end) and all(map(_is_plain, start))})


def answered(noted, found, packages):
    """
    List the calls that ask for an address, with the route that answers.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        Everything noted, by what it is.
    found : list of find.Entry
        Where work enters.
    packages : list of str
        The folder of every package.

    Yields
    ------
    clue : rules.clues.Kept
        The call.
    routes : list of find.Entry
        As `Routes.answer` gives them. Calls that no route here answers are left out.
    """
    routes, meanings = Routes(found, packages), Meanings(noted)
    set_up = {}
    for entry in found:
        set_up.setdefault((entry.file, entry.line), []).append(_parts(entry.path))
    for clue in noted.get("ask", ()):
        before, path = clue.data["from"], clue.data["path"]
        if base := clue.data.get("base"):
            base = meanings.of(clue.file, base)
            before, path = ("", base.rstrip("/") + path) if base.startswith("/") else (base if "://" in base else before, path)
        asked, here = _parts(path), set_up.get((clue.file, clue.lines[0]), ())
        # Somebody else's, or a route being set up.
        if ELSEWHERE.match(before) or any(_fit(asked, theirs[-len(asked) :]) for theirs in here):
            continue
        if answer := routes.answer(clue.file, clue.data["method"], path, not before):
            yield clue, answer


def _parts(path):
    """
    Split a path.

    Parameters
    ----------
    path : str
        The path.

    Returns
    -------
    list of str
        What stands between the slashes. A setting in front of a part is left out, as in `${CONTEXT_PATH}v1`: it is mostly empty.
    """
    return [SETTING.sub("", part) for part in path.split("/") if part]


def _is_plain(part):
    """
    Tell whether a part of a route's path stands for itself.

    Parameters
    ----------
    part : str
        The part.

    Returns
    -------
    bool
        Whether it does.
    """
    return not (PARAMETER.fullmatch(part) or REST.fullmatch(part))


def _fit(asked, route):
    """
    Say how well a route fits an address.

    Parameters
    ----------
    asked : list of str
        The parts of the address.
    route : list of str
        Those of the route.

    Returns
    -------
    tuple of int or None
        More is better: 2 for each part that is the same, 1 for one the route takes any text for, 0 for the rest of a path. None
        when it doesn't fit, or only because the route takes any path. A part that isn't known only fits one that takes any text,
        since a guess may be wrong.
    """
    rank = []
    for at, part in enumerate(route):
        if REST.fullmatch(part):
            return (*rank, 0) if 2 in rank else None
        if at >= len(asked):
            return None
        if PARAMETER.fullmatch(part):
            rank.append(1)
        elif part == asked[at]:
            rank.append(2)
        else:
            return None
    return tuple(rank) if len(asked) == len(route) else None


def _shared_start(paths):
    """
    Find how most routes start, which a client often leaves out.

    Parameters
    ----------
    paths : list of list of str
        The parts of each route's path.

    Returns
    -------
    list of str
        The longest start that at least three in four have, such as ``["api", "v1"]``.
    """
    start = []
    while True:
        size = len(start)
        after = Counter(path[size] for path in paths if path[:size] == start and len(path) > size and _is_plain(path[size]))
        [(part, times)] = after.most_common(1) or [("", 0)]
        if not times or times * 4 < len(paths) * 3:
            return start
        start = [*start, part]
