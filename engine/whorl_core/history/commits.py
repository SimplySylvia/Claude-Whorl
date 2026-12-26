"""Ask git which commits a repo has, and which of them changed something that Whorl reads."""

import hashlib
from typing import NamedTuple

from ..source.files import ask_git, is_read


class Commit(NamedTuple):
    """
    A commit on the way back from the newest one.

    Attributes
    ----------
    id : str
        Its full hash.
    at : int
        When it was made, in seconds since 1970.
    title : str
        The first line of its message.
    """

    id: str
    at: int
    title: str


def commits_back(root, most):
    """
    List the newest commits. A merge counts once, without the commits it brought.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    most : int
        How many to list at most.

    Returns
    -------
    list of Commit
        The newest first.
    str or None
        Why there are no older ones: ``first``, or ``shallow`` when this copy of the repo doesn't have them. None when
        there are more.
    """
    listed = ask_git(root, "log", "--first-parent", f"--max-count={most + 1}", "-z", "--format=%H%x09%ct%x09%s").split("\0")
    found = [Commit(id, int(at), title) for id, at, title in (line.split("\t", 2) for line in listed if line)]
    if len(found) > most:
        return found[:most], None
    is_shallow = ask_git(root, "rev-parse", "--is-shallow-repository").strip() == "true"
    return found, "shallow" if is_shallow else "first"


def code_of(root, commit):
    """
    Name the code of a commit by what is in it.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    commit : str
        Its hash.

    Returns
    -------
    str
        The same for two commits whose maps are the same, since no file that Whorl reads differs.
    """
    entries = (entry for entry in ask_git(root, "ls-tree", "-r", "-z", commit).split("\0") if entry.startswith("100"))
    read = sorted(entry for entry in entries if is_read(entry.partition("\t")[2]))
    return hashlib.sha1("\0".join(read).encode("utf-8", "surrogateescape")).hexdigest()


def compare(root, older, newer):
    """
    Say how much changed between two commits.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    older, newer : str
        Their hashes.

    Returns
    -------
    files : int
        How many files differ that Whorl reads.
    lines : int
        How many lines were added to them or taken away.
    renamed : dict of str to str
        For each file that has another path in the older commit, by its path in the newer one.
    """
    words = ask_git(root, "diff", "--numstat", "-z", "--find-renames", older, newer).split("\0")
    files, lines, renamed = 0, 0, {}
    while len(words) > 1:
        added, taken, path = words.pop(0).split("\t", 2)
        if not path:  # a rename has both paths behind it
            before, path = words.pop(0), words.pop(0)
            if is_read(path) and is_read(before):
                renamed[path] = before
        if is_read(path):
            files += 1
            lines += sum(int(part) for part in (added, taken) if part.isdigit())
    return files, lines, renamed
