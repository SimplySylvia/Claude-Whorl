"""Check out old commits in a copy that nobody sees, so that the person's own files are left alone."""

import contextlib
import os
import tempfile
from pathlib import Path

from ..source.files import ask_git

QUIETLY = ("-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false", "-c", "core.longpaths=true")
"""Settings for the copy: no hook of the person's runs, and files are as git has them."""


@contextlib.contextmanager
def hidden_copy(root):
    """
    Make a copy of a repo with nothing checked out.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Yields
    ------
    pathlib.Path
        The copy, in a folder of the system's that goes away. It has the repo's name, and it reads the commits from the repo itself,
        so making it takes no time.
    """
    # A checkout may start programs that fetch large files, which a map has no use for.
    before = os.environ.get("GIT_LFS_SKIP_SMUDGE")
    os.environ["GIT_LFS_SKIP_SMUDGE"] = "1"
    try:
        with tempfile.TemporaryDirectory(prefix="whorl-", ignore_cleanup_errors=True) as folder:
            copy = Path(folder) / root.name
            ask_git(folder, *QUIETLY, "clone", "--quiet", "--shared", "--no-checkout", str(root), str(copy))
            yield copy
    finally:
        if before is None:
            del os.environ["GIT_LFS_SKIP_SMUDGE"]
        else:
            os.environ["GIT_LFS_SKIP_SMUDGE"] = before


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
