"""Read a whole repo: list its files, then get the facts of each from the cache or from the code."""

import os
from concurrent.futures import ProcessPoolExecutor

from .. import facts
from ..packages import ready
from .cache import keep, recall
from .files import code_files, holds, language

MANY = 100
"""From this many unread files on, the work is shared between processes."""


def scan(root, tell):
    """
    Read every code file in a repo.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    tell : collections.abc.Callable
        Called with a line for the person when something slow is about to start.

    Returns
    -------
    files : dict of str to dict
        The facts of each file, by its path from the root, sorted.
    read : int
        How many had to be read. The rest came from the cache.
    """
    hashes = code_files(root)
    files = {path: recall(blob, language(path)) for path, blob in hashes.items()}
    unread = [(str(root), path, hashes[path]) for path, known in files.items() if known is None]
    if unread:
        ready(tell)
        for (_, path, _), found in zip(unread, _read_all(unread)):
            files[path] = found
    return {path: known for path, known in files.items() if known is not None}, len(unread)


def _read_all(jobs):
    """
    Read files, in several processes when there are many.

    Parameters
    ----------
    jobs : list of tuple of str
        The arguments of `read_file` for each file.

    Returns
    -------
    list of dict or None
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
    dict or None
        The facts, or None when the file has gone since it was listed.
    """
    root, path, blob = job
    try:
        with open(os.path.join(root, path), "rb") as file:
            code = file.read()
    except OSError:
        return None
    found = facts.extract(code, language(path))
    if holds(code, blob):  # not when the file was saved again after it was listed
        keep(blob, language(path), found)
    return found
