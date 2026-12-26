"""The sorts of things an app can be deployed on, whichever cloud they are in."""

from typing import NamedTuple

RUNS = ("service", "function", "job", "site", "machine")
"""Sorts that run or serve an app's own code."""

STORES = ("database", "cache", "search", "bucket", "disk")
"""Sorts that keep something."""

WORK = ("queue", "topic", "workflow", "schedule")
"""Sorts that hand out work."""

EDGES = ("way in", "way out")
"""Sorts at the edge of the network."""

ASIDE = ("network", "")
"""Sorts that no wire leads to or passes."""


class Sort(NamedTuple):
    """
    What a type of resource is.

    Attributes
    ----------
    sort : str
        One of the words above, or ``secret``, ``sign-in``, ``email``, ``analytics`` or ``module``. ``helper`` for what only
        joins others, such as a listener of a load balancer.
    about : str
        What the cloud calls it.
    facts : tuple of tuple of (str, str)
        What is worth telling: a word for it, and the way to it in the settings.
    name : tuple of str
        The settings that name it, best first.
    """

    sort: str
    about: str = ""
    facts: tuple = ()
    name: tuple = ("name",)


class Cloud(NamedTuple):
    """
    What Whorl knows about one cloud.

    Attributes
    ----------
    name : str
        Its name.
    types : dict of str to Sort
        Each type of resource that has a box.
    turned : dict of str to str
        For a type that joins others, the setting that names what comes before it. ``aws_lb_listener`` names its load balancer,
        and traffic goes from there to the listener.
    aside : tuple of str
        How the types begin that say nothing about who talks to whom, such as networks and log groups.
    skipped : dict of str to tuple of str
        Settings that lead to something the app itself has nothing to do with, by type.
    """

    name: str
    types: dict
    turned: dict
    aside: tuple
    skipped: dict
