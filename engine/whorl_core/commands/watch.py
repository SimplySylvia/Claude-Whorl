"""``whorl watch``: bring the open page up to date after each commit."""

import gc
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

from ..export.make import NothingToMap, make_map
from ..history import background
from ..packages import PackagesMissing
from ..page.stops import last_commit
from ..page.write import write_view
from ..rules.dismissed import BadDismissal
from ..rules.settings import BadSettings
from ..source.commits import describe, is_midway, newest_commit
from ..source.files import NotARepo, repo_root
from .report import tell

EVERY_S = 0.5
"""How long to wait before looking at the repo's commit again."""


def add_command(commands):
    """
    Declare ``whorl watch`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("watch", help="keep the open page up to date with each commit")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.add_argument("--once", action="store_true", help="look once, and stop")
    parser.set_defaults(run=run)


def run(args):
    """
    Look at the repo's commit, and update the page when it is another one.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the folder isn't in a repo, or when the one look of ``--once`` failed, else 0.

    Notes
    -----
    A commit that can't be mapped, such as one with a mistake in the settings, is told about once. The next one is tried again.
    """
    try:
        root = repo_root(args.folder)
    except NotARepo as e:
        tell(e)
        return 1
    if args.once:
        gc.disable()  # it ends at once, and looking for memory to free takes a tenth of the time
        return 0 if _follow(root, last_commit(root / ".whorl" / "view"))[1] else 1
    print("Following this repo's commits. The open page updates by itself. Stop with Ctrl+C.", flush=True)
    seen = last_commit(root / ".whorl" / "view")
    try:
        while True:
            seen, _ = _follow(root, seen)
            time.sleep(EVERY_S)
    except KeyboardInterrupt:
        return 0


def _follow(root, seen):
    """
    Update the page if the repo is at another commit.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    seen : str or None
        The commit that was dealt with last.

    Returns
    -------
    str or None
        The commit that is dealt with now.
    bool
        Whether all went well. True when there was nothing to do.
    """
    commit = newest_commit(root)
    if commit in (None, seen) or is_midway(root):
        return seen, True
    began = time.perf_counter()
    try:
        with ThreadPoolExecutor(1) as aside:  # git takes a while to compare the two commits, and the map needn't wait for it
            asked = aside.submit(describe, root, commit, last_commit(root / ".whorl" / "view"))
            graph, findings = make_map(root, tell)
            about = asked.result()
        write_view(root / ".whorl", graph, findings, commit=about)
        background.start(root)
    except (NotARepo, NothingToMap, BadSettings, BadDismissal, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return commit, False
    print(f"{commit[:7]}  {about['title']}  ({time.perf_counter() - began:.1f} s)", flush=True)
    return commit, True
