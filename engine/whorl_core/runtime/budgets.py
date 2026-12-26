"""Read how long a team lets each request and job take, from ``.whorl/config.toml`` in its repo."""

import re
from typing import NamedTuple

from ..rules.settings import PLACE, BadSettings, read_file

LIMIT = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|s|min)")
"""How a time is written."""

UNITS = {"ms": 1, "s": 1000, "min": 60_000}
"""How many milliseconds each unit is."""

EVERY = {"requests": ("route",), "jobs": ("queue", "timer")}
"""The names that stand for everything of a kind."""

HOLES = re.compile(r":\w+(\{[^/]*\})?\??|\[+(\.\.\.)?\w+\]+|\{\*?\w+\}|\*\w*")
"""How the frameworks write a part of a route that stands for any text."""


class Budget(NamedTuple):
    """
    How long something may take.

    Attributes
    ----------
    name : str
        What it is for, as the team wrote it.
    ms : float
        The time that 95 in 100 have to stay within.
    kinds : tuple of str
        The kinds of entry it is for. Those of `entries.find.Entry`.
    method : str
        The web method, or empty for all.
    path : re.Pattern or None
        The routes or the queues it is for. None for all.
    exact : bool
        Whether it names one, without a ``*`` that stands for many.
    """

    name: str
    ms: float
    kinds: tuple
    method: str = ""
    path: re.Pattern = None
    exact: bool = False

    def fits(self, entry):
        """
        Tell whether it is for a request or a job.

        Parameters
        ----------
        entry : entries.find.Entry
            Where that enters.

        Returns
        -------
        bool
            Whether it is.
        """
        if entry.kind not in self.kinds or self.method not in ("", entry.method):
            return False
        return self.path is None or bool(self.path.fullmatch(shape(entry.path)))


def read_budgets(root):
    """
    Read the budgets of a repo.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    list of Budget
        The closest first: one that names a route comes before one for many, and that before one for all.

    Raises
    ------
    BadSettings
        When one can't be understood.
    """
    section = read_file(root).get("budgets", {})
    if not isinstance(section, dict):
        raise BadSettings(f"{PLACE}: budgets must be a section, [budgets]")
    found = [_budget(name, said) for name, said in section.items()]
    return sorted(found, key=lambda one: (one.path is None, not one.exact, not one.method, -len(one.name), one.name))


def budget_for(budgets, entry):
    """
    Choose the budget of a request or a job.

    Parameters
    ----------
    budgets : list of Budget
        From `read_budgets`.
    entry : entries.find.Entry
        Where it enters.

    Returns
    -------
    float or None
        The time in milliseconds. None when the team set none.
    """
    return next((one.ms for one in budgets if one.fits(entry)), None)


def shape(path):
    """
    Write a route so that it is the same whichever framework wrote it.

    Parameters
    ----------
    path : str
        Such as ``/users/:id`` or ``/users/[id]``. The name of a queue stays as it is.

    Returns
    -------
    str
        For example ``/users/*``.
    """
    return HOLES.sub("*", path).rstrip("/") or path


def _budget(name, said):
    """
    Understand one line of the section.

    Parameters
    ----------
    name : str
        What it is for.
    said : object
        The time.

    Returns
    -------
    Budget
        The budget.

    Raises
    ------
    BadSettings
        When the name or the time isn't one.
    """
    time = LIMIT.fullmatch(said.strip()) if isinstance(said, str) else None
    ms = float(time[1]) * UNITS[time[2]] if time else 0
    if not ms:
        raise BadSettings(f'{PLACE}: budgets."{name}" is {said!r}, and must be a time such as "300 ms", "2 s" or "5 min"')
    if name in EVERY:
        return Budget(name, ms, EVERY[name])
    words = re.fullmatch(r"(?:([A-Z]+) +)?(/\S*)|queue +(\S.*)", name)
    if not words:
        raise BadSettings(f'{PLACE}: there is no budgets."{name}". There is requests, jobs, "/a/route", "GET /a/route" and "queue a-name"')
    kinds, asked = (("queue",), words[3]) if words[3] else (("route",), words[2])
    # A name such as `:id` stands for the hole in that one route, and a `*` for any text, so also for `/users/me`.
    parts = re.split(r"(\*\*|\*)", asked)
    path = re.compile("".join({"**": ".*", "*": "[^/]*"}.get(part) or re.escape(HOLES.sub("*", part)) for part in parts))
    return Budget(name, ms, kinds, words[1] or "", path, "*" not in asked)
