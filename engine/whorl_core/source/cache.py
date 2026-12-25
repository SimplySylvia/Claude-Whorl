"""Keep the facts of each file by what it holds, so that the same content is only ever read once."""

import json
import os
import tempfile
from pathlib import Path

from ..facts import VERSION
from ..packages import data_folder
from ..rules.registry import VERSION as LOOKING


def _place(blob, language):
    """
    Choose where the facts of some content are kept.

    Parameters
    ----------
    blob : str
        The hash git gives the content.
    language : str
        The reader, which reads the same content differently.

    Returns
    -------
    pathlib.Path
        The file.
    """
    return data_folder() / "facts" / f"v{VERSION}.{LOOKING}" / blob[:2] / f"{blob[2:]}.{language}.json"


def recall(blob, language):
    """
    Look up facts that were read before.

    Parameters
    ----------
    blob : str
        The hash git gives the content.
    language : str
        The reader.

    Returns
    -------
    dict or None
        The facts, or None when they were never kept or the copy is damaged.
    """
    try:
        return json.loads(_place(blob, language).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def keep(blob, language, facts):
    """
    Keep the facts of some content.

    Parameters
    ----------
    blob : str
        The hash git gives the content.
    language : str
        The reader.
    facts : dict
        From ``facts.extract``.

    Notes
    -----
    The file appears whole or not at all, because a hook and a command may write it at the same moment. A folder that
    can't be written to only costs time, so it isn't an error.
    """
    place = _place(blob, language)
    try:
        place.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(dir=place.parent)
    except OSError:
        return
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            json.dump(facts, file, separators=(",", ":"))
        os.replace(name, place)
    except OSError:
        Path(name).unlink(missing_ok=True)
