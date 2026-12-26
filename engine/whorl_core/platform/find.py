"""Find each platform that a repo's files describe."""

import re
from typing import NamedTuple

from ..packages import ready
from .compose import FILE, read_compose
from .kubernetes import read_kubernetes
from .modules import open_modules
from .parts import read_parts
from .sorts import RUNS

ASIDE = re.compile(r"(^|/)(examples?|samples?|tests?|testdata|fixtures|templates?|node_modules|\.terraform)/")
"""Folders whose files deploy nothing of the app's own."""

ENVIRONMENTS = (
    "prod",
    "production",
    "prd",
    "live",
    "main",
    "stage",
    "staging",
    "dev",
    "development",
    "local",
    "devcontainer",
    "test",
    "testing",
    "e2e",
    "ci",
    "benchmarks",
    "bench",
)
"""Names of environments, the one that counts most first."""

ALIKE = 0.7
"""How much of two platforms has to be the same for them to be one platform in two environments."""

FEWEST = 2
"""How many parts make a platform, unless something in it runs code."""

ORDER = ("Terraform", "Cloud Run", "Kubernetes", "Docker Compose")
"""What describes a platform, the one that is surest to be in use first."""


class Platform(NamedTuple):
    """
    All that is deployed together.

    Attributes
    ----------
    folder : str
        Where its files are, or its file when it has only one. Empty for the top of the repo.
    by : str
        What reads the files: ``Terraform``, ``Kubernetes``, ``Cloud Run`` or ``Docker Compose``.
    also : tuple of str
        Other places that deploy the same again, for another environment.
    parts : list of parts.Part
        What it is made of.
    wires : list of parts.Wire
        Who uses what in it.
    renamed : tuple of (str, str)
        The old and the new address of what these files say has another name now, from `modules.Module.renamed`.
    """

    folder: str
    by: str
    also: tuple
    parts: list
    wires: list
    renamed: tuple = ()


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
        Those in a cloud first, then those with the most that runs code.

    Raises
    ------
    packages.PackagesMissing
        When what reads the files can't be installed.
    """
    read = {
        path: text for path, text in texts.items() if path.endswith((".tf", ".tofu", ".yml", ".yaml")) and not ASIDE.search(path)
    }
    if read:
        ready()
    terraform = {path: text for path, text in read.items() if path.endswith((".tf", ".tofu"))}
    compose = {path: text for path, text in read.items() if FILE.fullmatch(path.rpartition("/")[2])}
    found = []
    for module in open_modules(terraform):
        found.append(Platform(module.folder, "Terraform", (), *read_parts([*module.resources()]), tuple(module.renamed())))
    for folder, by, parts, wires in read_kubernetes({path: read[path] for path in read.keys() - terraform.keys() - compose.keys()}):
        found.append(Platform(folder, by, (), parts, wires))
    for path, parts, wires in read_compose(compose):
        found.append(Platform(path, "Docker Compose", (), parts, wires))
    kept = _one_for_each([one for one in found if _is_one(one)])
    return sorted(kept, key=lambda one: (ORDER.index(one.by), _rank(one.folder), -_running(one), -len(one.parts), one.folder))


def _is_one(platform):
    """
    Tell whether what was read is worth a picture.

    Parameters
    ----------
    platform : Platform
        What was read.

    Returns
    -------
    bool
        Whether something in it runs code, or it is in a cloud and has several parts.
    """
    return _running(platform) > 0 or platform.by == "Terraform" and len(platform.parts) >= FEWEST


def _running(platform):
    """
    Count what runs the app's own code.

    Parameters
    ----------
    platform : Platform
        The platform.

    Returns
    -------
    int
        How many parts do.
    """
    return sum(part.sort in RUNS and bool(part.containers) for part in platform.parts)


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
    for one in sorted(found, key=lambda one: (_rank(one.folder), -len(one.parts), len(one.folder), one.folder)):
        same = next((at for at, other in enumerate(kept) if _alike(one, other)), None)
        if same is None:
            kept.append(one)
        else:
            parts = _with_builds(kept[same].parts, one.parts)
            kept[same] = kept[same]._replace(also=(*kept[same].also, one.folder), parts=parts)
    return kept


def _with_builds(parts, others):
    """
    Add where images are built, when only the files for another environment say so.

    Parameters
    ----------
    parts : list of parts.Part
        The parts to add it to.
    others : list of parts.Part
        Those of the other environment.

    Returns
    -------
    list of parts.Part
        The same parts.
    """
    built = {part.address: [box.built for box in part.containers] for part in others}
    made = []
    for part in parts:
        there = built.get(part.address, [])
        if len(there) == len(part.containers) and any(there):
            boxes = zip(part.containers, there, strict=True)
            part = part._replace(containers=tuple(box._replace(built=box.built or place) for box, place in boxes))
        made.append(part)
    return made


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
        Whether most of what either has is in both, by the names in the files. For Docker Compose, all of the first is enough.
    """
    if one.by != other.by:
        return False
    left, right = ({part.address for part in each.parts} for each in (one, other))
    if one.by == "Docker Compose" and left <= right:  # a file that only adds to the other, such as how to build it
        return True
    return len(left & right) >= ALIKE * len(left | right)
