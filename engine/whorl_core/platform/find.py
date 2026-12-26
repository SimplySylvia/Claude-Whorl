"""Find each platform that a repo's files describe."""

import re
from typing import NamedTuple

from ..packages import ready
from .modules import open_modules
from .parts import read_parts

ASIDE = re.compile(r"(^|/)(examples?|samples?|tests?|testdata|fixtures|templates?|node_modules|\.terraform)/")
"""Folders whose files deploy nothing of the app's own."""

ENVIRONMENTS = ("prod", "production", "prd", "live", "main", "stage", "staging", "dev", "development", "test")
"""Names of environments, the one that counts most first."""

ALIKE = 0.7
"""How much of two platforms has to be the same for them to be one platform in two environments."""

FEWEST = 2
"""How many parts make a platform, unless something in it runs code."""


class Platform(NamedTuple):
    """
    All that is deployed together.

    Attributes
    ----------
    folder : str
        Where its files are. Empty for the top of the repo.
    also : tuple of str
        Other folders that deploy the same again, for another environment.
    parts : list of parts.Part
        What it is made of.
    wires : list of parts.Wire
        Who uses what in it.
    """

    folder: str
    also: tuple
    parts: list
    wires: list


def platforms(texts):
    """
    Find what a repo is deployed on.

    Parameters
    ----------
    texts : dict of str to str
        The repo's settings files, by path. Those that deploy nothing are passed over.

    Returns
    -------
    list of Platform
        Those with the most that runs code first.

    Raises
    ------
    packages.PackagesMissing
        When what reads the files can't be installed.
    """
    terraform = {path: text for path, text in texts.items() if path.endswith((".tf", ".tofu")) and not ASIDE.search(path)}
    if terraform:
        ready()
    found = []
    for module in open_modules(terraform):
        parts, wires = read_parts([*module.resources()])
        if len(parts) >= FEWEST or any(part.containers for part in parts):
            found.append(Platform(module.folder, (), parts, wires))
    found = _one_for_each(found)
    return sorted(found, key=lambda one: (-sum(bool(part.containers) for part in one.parts), -len(one.parts), one.folder))


def _one_for_each(found):
    """
    Keep one of those that are the same in several environments.

    Parameters
    ----------
    found : list of Platform
        All.

    Returns
    -------
    list of Platform
        The one for production of each, or else the one with the most in it. It names the folders of the others.
    """
    kept = []
    for one in sorted(found, key=lambda one: (_rank(one.folder), -len(one.parts), one.folder)):
        same = next((at for at, other in enumerate(kept) if _alike(one, other)), None)
        if same is None:
            kept.append(one)
        else:
            kept[same] = kept[same]._replace(also=(*kept[same].also, one.folder))
    return kept


def _rank(folder):
    """
    Say how much an environment counts, by its folder's name.

    Parameters
    ----------
    folder : str
        The folder.

    Returns
    -------
    int
        Lower counts more. A name that says nothing comes after production and before the others.
    """
    words = re.split(r"[/_.-]", folder.lower())
    ranks = [ENVIRONMENTS.index(word) for word in words if word in ENVIRONMENTS]
    return min(ranks, default=ENVIRONMENTS.index("stage") - 1)


def _alike(one, other):
    """
    Tell whether two platforms are the same but for the environment.

    Parameters
    ----------
    one : Platform
        A platform.
    other : Platform
        Another one.

    Returns
    -------
    bool
        Whether most of what either has is in both, by the names in the files.
    """
    left, right = ({part.address for part in each.parts} for each in (one, other))
    return len(left & right) >= ALIKE * len(left | right)
