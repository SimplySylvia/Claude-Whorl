"""Ask git which commit a repo is at, and what is known about it."""

from .files import NotARepo, ask_git

MIDWAY = ("rebase-merge", "rebase-apply")
"""What git keeps in its own folder while a rebase is under way."""


def newest_commit(root):
    """
    Get the commit a repo is at.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    str or None
        Its full hash, or None when nothing was ever committed.
    """
    try:
        return ask_git(root, "rev-parse", "--verify", "--quiet", "HEAD").strip()
    except NotARepo:
        return None


def is_edited(root):
    """
    Tell whether a repo's files differ from its newest commit.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    bool
        Whether a file was changed, added or removed since. What Whorl itself writes doesn't count.
    """
    return bool(ask_git(root, "status", "--porcelain", "-z", "--", ".", ":(exclude).whorl"))


def is_midway(root):
    """
    Tell whether a rebase is under way, which goes through many commits that nobody stops to look at.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    bool
        Whether it is.
    """
    paths = ask_git(root, "rev-parse", *(word for name in MIDWAY for word in ("--git-path", name))).splitlines()
    return any((root / path).exists() for path in paths)


def main_branch(root):
    """
    Find the branch that others go into.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    str
        The one that the server named when the repo was cloned, else ``main`` or ``master``, from the server if it is there.

    Raises
    ------
    source.files.NotARepo
        When the repo has none of them.
    """
    for name in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        try:
            ask_git(root, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")
            return name
        except NotARepo:
            continue
    raise NotARepo("no branch called main or master. Name the one that this branch goes into, with --compare")


def describe(root, commit, before=None):
    """
    Say what a commit is, for the page.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    commit : str
        Its full hash.
    before : str, optional
        The commit that was shown before it.

    Returns
    -------
    dict
        ``id``, ``title``, ``at``, when it was made in seconds since 1970, and ``branch`` unless none is checked out. With
        ``before``, also ``files``, how many differ between the two, and ``commits``, how many were made since. Those two
        are left out when git no longer has the old one.
    """
    made, title = ask_git(root, "log", "-1", "--format=%ct%n%s", commit).rstrip("\n").split("\n", 1)
    about = {"id": commit, "title": title, "at": int(made)}
    try:
        about["branch"] = ask_git(root, "symbolic-ref", "--quiet", "--short", "HEAD").strip()
    except NotARepo:
        pass
    if before and before != commit:
        try:
            files = ask_git(root, "diff", "--name-only", "-z", "--no-renames", before, commit)
            about["files"] = files.count("\0")
            about["commits"] = int(ask_git(root, "rev-list", "--count", f"{before}..{commit}"))
        except NotARepo:
            pass
    return about
