"""Check out old commits in a copy that nobody sees, so that the person's own files are left alone."""

import contextlib
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

from ..source.files import ask_git

QUIETLY = (
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.autocrlf=false",
    "-c",
    "advice.detachedHead=false",
    "-c",
    "core.longpaths=true",
)
"""Settings for the copy: no hook of the person's runs, and files are as git has them."""


START = "whorl-"
"""How the name of the folder with a copy begins."""


@contextlib.contextmanager
def hidden_copy(root, note):
    """
    Make a copy of a repo with nothing checked out.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    note : pathlib.Path
        A file to write down in where the copy is. When a computer is switched off halfway the copy stays behind, and the next call
        with the same note deletes it.

    Yields
    ------
    pathlib.Path
        The copy, in a folder of the system's that goes away. It has the repo's name, and it reads the commits from the repo itself,
        so making it takes no time.
    """
    _delete_left(note)
    # A checkout may start programs that fetch large files, which a map has no use for.
    before = os.environ.get("GIT_LFS_SKIP_SMUDGE")
    os.environ["GIT_LFS_SKIP_SMUDGE"] = "1"
    try:
        with tempfile.TemporaryDirectory(prefix=START, ignore_cleanup_errors=True) as folder:
            note.write_text(folder, encoding="utf-8")
            copy = Path(folder) / root.name
            ask_git(folder, *QUIETLY, "clone", "--quiet", "--shared", "--no-checkout", str(root), str(copy))
            yield copy
        note.unlink(missing_ok=True)
    finally:
        if before is None:
            del os.environ["GIT_LFS_SKIP_SMUDGE"]
        else:
            os.environ["GIT_LFS_SKIP_SMUDGE"] = before


def _delete_left(note):
    """
    Delete the copy that a process left behind when it was stopped from outside.

    Parameters
    ----------
    note : pathlib.Path
        As in `hidden_copy`. A folder that isn't one of these copies is left alone.
    """
    try:
        left = Path(note.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if left.name.startswith(START) and left.parent == Path(tempfile.gettempdir()) and not left.is_symlink():
        shutil.rmtree(left, ignore_errors=True)


def check_out(copy, commit):
    """
    Put the files of a commit in the copy.

    Parameters
    ----------
    copy : pathlib.Path
        The copy, from `hidden_copy`.
    commit : str
        The commit's hash.
    """
    ask_git(copy, *QUIETLY, "checkout", "--quiet", "--force", "--detach", commit)


def copy_store(store, to):
    """
    Start from the map of today, so that the first commit isn't mapped from nothing.

    Parameters
    ----------
    store : pathlib.Path
        The store of the repo, which may not be there.
    to : pathlib.Path
        Where the copy goes.
    """
    if not store.exists():
        return
    with contextlib.closing(sqlite3.connect(store, timeout=60)) as db, contextlib.closing(sqlite3.connect(to)) as copy:
        db.backup(copy)
