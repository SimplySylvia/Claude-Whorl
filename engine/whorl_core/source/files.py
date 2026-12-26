"""List a repo's code files with git, which already knows what to ignore and what has changed."""

import hashlib
import re
import subprocess
from pathlib import Path

LANGUAGES = {".ts": "ts", ".mts": "ts", ".cts": "ts", ".tsx": "tsx", ".py": "py"}
"""The reader for each kind of file."""

DECLARATIONS = (".d.ts", ".d.mts", ".d.cts")
"""Files that only describe types, so nothing in them runs."""


SETTINGS = re.compile(r"package\.json|[tj]sconfig(\.[\w.-]+)?\.json")
"""The names of files that say where imports lead."""

SYSTEM = re.compile(
    r"project\.json|pnpm-workspace\.yaml|Dockerfile(\.[\w-]+)?|wrangler\.(toml|jsonc?)|vercel\.json|fly\.toml|Procfile|serverless\.ya?ml|[\w-]+\.prisma"
    r"|pyproject\.toml|Pipfile|requirements([.-][\w.-]+)?\.txt|[\w.-]+\.(tf|tofu)|(docker-|podman-)?compose([.-][\w.-]+)?\.ya?ml"
)
"""
The names of files that say what a repo is made of: its apps, where they run, and its database.

Terraform's state and its ``.tfvars`` are not among them, and neither are ``.env`` files. They hold passwords.
"""

SAID = ".whorl/overrides.json"
"""The file in which a team corrects what Whorl got wrong about where the app runs."""

OBJECTS = re.compile(
    r"(^|/)(k8s|kubernetes|kube|manifests?|deploy|deployments?|infra|infrastructure|cloud-?run)/(?!.*\btemplates/).*\.ya?ml"
    r"|(^|.*/)([\w-]+[.-])?(service|deployment|statefulset|cronjob|job|ingress|cloud-?run)([.-][\w-]+)*\.ya?ml"
)
"""The paths of files that may hold objects for Kubernetes or Cloud Run. What is in them decides."""


class NotARepo(Exception):
    """The folder isn't in a git repo, or git isn't on this machine."""


def repo_root(folder):
    """
    Find the top of the repo that a folder is in.

    Parameters
    ----------
    folder : str or pathlib.Path
        The folder.

    Returns
    -------
    pathlib.Path
        The repo's own folder.
    """
    return Path(ask_git(folder, "rev-parse", "--show-toplevel").rstrip("\n"))


def code_files(root):
    """
    List every code file Whorl can read.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to str
        As `_hashed` returns it.
    """
    return _hashed(root, language)


def map_files(root):
    """
    List every file the map is made from, asking git once.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    code : dict of str to str
        The code files, as `code_files` lists them.
    settings : dict of str to str
        The files that say where imports lead and what the repo is made of, in the same form.
    """
    found = _hashed(root, is_read)
    settings = {path: blob for path, blob in found.items() if _is_settings(path)}
    return {path: blob for path, blob in found.items() if path not in settings}, settings


def is_read(path):
    """
    Tell whether the map is made from a file.

    Parameters
    ----------
    path : str
        The file's path.

    Returns
    -------
    bool
        Whether it is code that Whorl reads, or settings.
    """
    return bool(language(path)) or _is_settings(path)


def _is_settings(path):
    """
    Tell whether a file says where imports lead, or what the repo is made of.

    Parameters
    ----------
    path : str
        The file's path.

    Returns
    -------
    bool
        Whether it does.
    """
    name = path.rpartition("/")[2]
    return bool(path == SAID or SETTINGS.fullmatch(name) or SYSTEM.fullmatch(name) or OBJECTS.search(path))


def _hashed(root, wanted):
    """
    List files with a hash of what they hold now, whether or not they are committed.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    wanted : collections.abc.Callable
        Whether to list a path.

    Returns
    -------
    dict of str to str
        The hash git gives what each file holds now, by its path from the root, sorted.

    Notes
    -----
    Git has the hash of a committed file at hand, so only files changed since then are hashed. Links and submodules are
    left out: what they lead to is read where it lives.
    """
    hashes, links = {}, set()
    for entry in _listed(root, "ls-files", "-z", "--stage"):
        about, path = entry.split("\t", 1)
        mode, blob, _ = about.split(" ")
        if not mode.startswith("100"):
            links.add(path)
        elif wanted(path):
            hashes[path] = blob
    changed = set(_listed(root, "ls-files", "-z", "--modified", "--others", "--exclude-standard"))
    changed = sorted(path for path in changed - links if wanted(path) and "\n" not in path)
    there = [path for path in changed if (root / path).is_file() and not (root / path).is_symlink()]
    for path in changed:
        hashes.pop(path, None)
    if there:
        hashes.update(zip(there, ask_git(root, "hash-object", "--stdin-paths", stdin="\n".join(there)).split()))
    return dict(sorted(hashes.items()))


def language(path):
    """
    Choose the reader for a file by its name.

    Parameters
    ----------
    path : str
        The file's path.

    Returns
    -------
    str or None
        ``ts``, ``tsx`` or ``py``, or None for a file Whorl doesn't read.
    """
    return None if path.endswith(DECLARATIONS) else LANGUAGES.get(Path(path).suffix)


def holds(code, blob):
    """
    Tell whether some content is what git's hash stands for.

    Parameters
    ----------
    code : bytes
        The content.
    blob : str
        The hash.

    Returns
    -------
    bool
        Whether they match, counting Windows line ends as plain ones, which is how git keeps them.
    """
    digest = hashlib.sha256 if len(blob) == 64 else hashlib.sha1
    forms = (code, code.replace(b"\r\n", b"\n"))
    return any(digest(b"blob %d\0" % len(form) + form).hexdigest() == blob for form in forms)


def _listed(root, *command):
    """
    Run a git command that ends each entry with a zero byte.

    Parameters
    ----------
    root : pathlib.Path
        Where to run it.
    *command : str
        Its words.

    Returns
    -------
    list of str
        The entries.
    """
    return [entry for entry in ask_git(root, *command).split("\0") if entry]


def who(root):
    """
    Say who is at work in a repo, by the name git puts on their commits.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    str
        The name, or ``someone`` when git has none.
    """
    try:
        return ask_git(root, "config", "user.name").strip() or "someone"
    except NotARepo:
        return "someone"


def ask_git(folder, *command, stdin=None):
    """
    Run git.

    Parameters
    ----------
    folder : str or pathlib.Path
        Where to run it.
    *command : str
        The words after ``git``.
    stdin : str, optional
        What to send it.

    Returns
    -------
    str
        What it printed.

    Raises
    ------
    NotARepo
        When it failed.
    """
    # Bytes, not text: Windows would change the line ends, and a path needn't be good UTF-8.
    sent = None if stdin is None else stdin.encode("utf-8", "surrogateescape")
    try:
        done = subprocess.run(["git", "-C", str(folder), *command], input=sent, capture_output=True)
    except OSError as e:
        raise NotARepo("git isn't on this machine") from e
    if done.returncode:
        raise NotARepo(done.stderr.decode("utf-8", "replace").strip().removeprefix("fatal: "))
    return done.stdout.decode("utf-8", "surrogateescape")
