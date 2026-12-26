"""Keep what people say about which app a part of the platform runs, in ``.whorl/overrides.json`` in the repo."""

import json

from ..own_folder import make_own_folder
from ..rules.settings import BadSettings

PLACE = ".whorl/overrides.json"
"""Where it is kept, from the top of the repo. The team commits it."""

KEY = "runs"
"""The part of the file that is about this."""


class BadOverrides(BadSettings):
    """The file can't be read, or what a person says can't be right. The message says why, for the person to read."""


def read_said(root):
    """
    Read what a repo's team said.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to (str or None)
        The folder of an app by the name of the part that runs it. None for a part that runs nothing of this repo.

    Raises
    ------
    BadOverrides
        When the file can't be read, as after a merge that left its marks in it.
    """
    said = _whole(root).get(KEY, {})
    if not isinstance(said, dict) or not all(one is None or isinstance(one, str) for one in said.values()):
        raise BadOverrides(f"{PLACE} can't be read: {KEY} needs a folder for each part")
    return said


def say_runs(root, part, folder):
    """
    Write down which app a part runs.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    part : str
        The name of the part.
    folder : str or None
        The app's folder, or None when the part runs nothing of this repo.
    """
    whole = {**_whole(root), KEY: dict(sorted({**read_said(root), part: folder}.items()))}
    make_own_folder((root / PLACE).parent)
    (root / PLACE).write_text(json.dumps(whole, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _whole(root):
    """
    Read all of the file.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict
        What it holds. Empty when there is none.
    """
    if not (root / PLACE).exists():
        return {}
    try:
        whole = json.loads((root / PLACE).read_text(encoding="utf-8"))
    except ValueError as e:
        raise BadOverrides(f"{PLACE} can't be read: {e}") from e
    if not isinstance(whole, dict):
        raise BadOverrides(f"{PLACE} can't be read: it holds no settings")
    return whole
