"""Find the files that import each other in a circle."""

from typing import NamedTuple

from ..join.recursion import groups


class Step(NamedTuple):
    """
    One import on the way round.

    Attributes
    ----------
    file : str
        The file with the import.
    to : str
        The file it leads to.
    use : str
        ``load``, ``later``, ``passes`` or ``runs``, as `facts.needs.needs` says, or ``first`` from a Python
        package's own file to one in its folder.
    line : int
        Its line.
    """

    file: str
    to: str
    use: str
    line: int


class Circle(NamedTuple):
    """
    Files that all lead back to each other.

    Attributes
    ----------
    way : tuple of Step
        A shortest way round. When there is one with an import that is needed while its file loads, it is one of those.
    group : tuple of str
        All files that can reach each other, by name.
    """

    way: tuple
    group: tuple

    @property
    def files(self):
        """
        Count the files that can reach each other.

        Returns
        -------
        int
            How many there are in all.
        """
        return len(self.group)

    @property
    def early(self):
        """
        Find the import on the way that is needed while its file loads.

        Returns
        -------
        Step or None
            The first one. None when all are only needed later.
        """
        return next((step for step in self.way if step.use == "load"), None)


def circles(db):
    """
    List the circles.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of Circle
        One for each group of files, by the first file on its way.
    """
    leads = {}
    for file, to, use, line in db.execute("SELECT file, to_file, use, line FROM needs ORDER BY file, number"):
        # A Python package's own file has always started to load before the files in its folder do.
        # An import in a function doesn't happen while files load, which is how people get out of a circle.
        if use == "inside" or _under(file, to):
            continue
        if _under(to, file):
            use = "first"
        known = leads.setdefault(file, {}).get(to)
        if known is None or (use == "load") > (known.use == "load"):
            leads[file][to] = Step(file, to, use, line)
    return ways_round(leads)


def _under(file, package):
    """
    Tell whether a file is in a package.

    Parameters
    ----------
    file : str
        Its path.
    package : str
        The path of another file. Only an ``__init__.py`` makes a package.

    Returns
    -------
    bool
        Whether it is in that folder or below.
    """
    return package.endswith("__init__.py") and file.startswith(package.removesuffix("__init__.py"))


def ways_round(leads):
    """
    List the circles in anything that leads to more of its kind.

    Parameters
    ----------
    leads : dict of str to dict of str to Step
        What each one leads to.

    Returns
    -------
    list of Circle
        As `circles` gives them.
    """
    found = [Circle(_way(leads, group), tuple(sorted(group))) for group in groups(leads)]
    return sorted(found, key=lambda circle: circle.way)


def _way(leads, group):
    """
    Choose the way round to show.

    Parameters
    ----------
    leads : dict of str to dict of str to Step
        The imports of each file, by the file they lead to.
    group : set of str
        The files that can all reach each other.

    Returns
    -------
    tuple of Step
        The way, from its first file by name.
    """
    inside = [step for file in sorted(group) for to, step in sorted(leads[file].items()) if to in group]
    best = None
    for first in [step for step in inside if step.use == "load"] or inside:
        way = _back(leads, group, first, len(best) if best else len(group) + 1)
        best = way or best
        if best and len(best) == 2:
            break
    start = min(range(len(best)), key=lambda at: best[at].file)
    return tuple(best[start:] + best[:start])


def _back(leads, group, first, limit):
    """
    Find a shortest way that starts with an import and leads back to its file.

    Parameters
    ----------
    leads : dict of str to dict of str to Step
        As in `_way`.
    group : set of str
        As in `_way`.
    first : Step
        The import.
    limit : int
        How many steps are too many.

    Returns
    -------
    list of Step or None
        The way. None when it isn't shorter than the limit.
    """
    ways, seen = [[first]], {first.to}
    for way in ways:  # grows while it is read, so shorter ways come first
        if way[-1].to == first.file:
            return way
        if len(way) + 1 >= limit:
            return None
        for to, step in sorted(leads[way[-1].to].items()):
            if to in group and to not in seen:
                seen.add(to)
                ways.append([*way, step])
    return None
