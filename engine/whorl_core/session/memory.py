"""Remember what a session started with."""

import hashlib
import json
import os
import time

from ..packages import data_folder

KEEP_DAYS = 30
"""How long an unused session is remembered."""


class Memory:
    """
    What is remembered about one session in one repo.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    session : str
        The session's id.

    Attributes
    ----------
    folder : pathlib.Path
        Where the sessions of this repo are kept.
    """

    def __init__(self, root, session):
        self.folder = data_folder() / "sessions" / _name(str(root))
        self._own = self.folder / f"{_name(session)}.json"
        self._last = self.folder / "last.json"

    def read(self):
        """
        Recall the session.

        Returns
        -------
        dict or None
            ``before``, what was found when it started; ``told``, what Claude was told since; ``said``, what the person was
            told last; ``graph_rev``, the map that was last looked at. None when the session is new.
        """
        return _read(self._own)

    def write(self, kept):
        """
        Remember the session, and forget the ones nobody came back to.

        Parameters
        ----------
        kept : dict
            As `read` gives it.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
        _write(self._own, kept)
        for file in self.folder.glob("*.json"):
            try:
                if time.time() - file.stat().st_mtime > KEEP_DAYS * 86400:
                    file.unlink()
            except OSError:  # another session was first
                pass

    def last_look(self):
        """
        Recall the last look that any session took at this repo.

        Returns
        -------
        dict
            ``high`` and ``med``, how many such findings were open, and ``seconds``, how long the rules took. Empty when there
            was none.
        """
        return _read(self._last) or {}

    def keep_look(self, look):
        """
        Remember a look at this repo.

        Parameters
        ----------
        look : dict
            As `last_look` gives it.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
        _write(self._last, look)


def _name(words):
    """
    Make a file name out of any words.

    Parameters
    ----------
    words : str
        The words.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    return hashlib.sha256(words.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def _read(file):
    """
    Read a file of this folder.

    Parameters
    ----------
    file : pathlib.Path
        The file.

    Returns
    -------
    dict or None
        What it holds. None when it isn't there or can't be read.
    """
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(file, kept):
    """
    Write a file at once, since two hooks can run at the same time.

    Parameters
    ----------
    file : pathlib.Path
        The file.
    kept : dict
        What it should hold.
    """
    part = file.with_suffix(f".{os.getpid()}")
    part.write_text(json.dumps(kept), encoding="utf-8")
    part.replace(file)
