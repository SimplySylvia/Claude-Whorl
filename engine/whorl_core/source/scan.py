"""Get the facts of a repo's files, from the cache or from the code."""

import os
from concurrent.futures import ProcessPoolExecutor

from .. import facts
from ..packages import ready
from ..rules.registry import looks_for
from .cache import forget_others, keep, recall
from .files import code_files, holds, language

MANY = 100
"""From this many unread files on, the work is shared between processes."""


class Facts(dict):
    """
    The facts of each file, by path, read when they are first asked for.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    hashes : dict of str to str
        The hash git gives each file, from `files.code_files`.
    tell : collections.abc.Callable
        Called with a line for the person when something slow is about to start.

    Attributes
    ----------
    fresh : int
        How many files had to be read. The rest came from the cache.
    """

    def __init__(self, root, hashes, tell):
        super().__init__()
        self.root, self.hashes, self.tell = root, hashes, tell
        self.fresh = 0

    def __missing__(self, path):
        """
        Get the facts of a file that hasn't been asked for before.

        Parameters
        ----------
        path : str
            The file.

        Returns
        -------
        dict
            Its facts.
        """
        self.read([path])
        return self[path]

    def read(self, paths):
        """
        Get the facts of many files at once, which is faster than one by one.

        Parameters
        ----------
        paths : list of str
            The files.
        """
        unread = []
        for path in paths:
            if (known := recall(self.hashes[path], language(path))) is None:
                unread.append((str(self.root), path, self.hashes[path]))
            else:
                self[path] = known
        if unread:
            ready(self.tell)
            forget_others()
            self.update(zip((path for _, path, _ in unread), _read_all(unread)))
            self.fresh += len(unread)


def scan(root, tell):
    """
    Read every code file in a repo.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    tell : collections.abc.Callable
        As in `Facts`.

    Returns
    -------
    Facts
        The facts of every file, sorted by path.
    """
    hashes = code_files(root)
    facts = Facts(root, hashes, tell)
    facts.read(list(hashes))
    return facts


def _read_all(jobs):
    """
    Read files, in several processes when there are many.

    Parameters
    ----------
    jobs : list of tuple of str
        The arguments of `read_file` for each file.

    Returns
    -------
    list of dict
        The facts of each, in the same order.
    """
    workers = min(os.cpu_count() or 1, 8)
    if len(jobs) < MANY or workers == 1:
        return [read_file(job) for job in jobs]
    with ProcessPoolExecutor(workers, initializer=ready) as pool:
        return list(pool.map(read_file, jobs, chunksize=16))


def read_file(job):
    """
    Read one file, and keep its facts for next time.

    Parameters
    ----------
    job : tuple of str
        The repo's root, the file's path from it, and git's hash of what it holds.

    Returns
    -------
    dict
        The facts. Those of an empty file when it has gone since it was listed.
    """
    root, path, blob = job
    try:
        with open(os.path.join(root, path), "rb") as file:
            code = file.read()
    except OSError:
        code = b""
    found = facts.extract(code, language(path), looks_for(language(path)))
    if holds(code, blob):  # not when the file was saved again after it was listed
        keep(blob, language(path), found)
    return found
