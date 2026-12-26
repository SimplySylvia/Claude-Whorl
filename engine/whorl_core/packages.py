"""Install the packages in ``engine/requirements*.txt`` the first time they are needed, and let Python import them."""

import hashlib
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path
from typing import NamedTuple

REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"
"""What reading code takes."""


class Needed(NamedTuple):
    """
    A list of packages.

    Attributes
    ----------
    file : pathlib.Path
        The list.
    what : str
        What it is for, in words for a person.
    """

    file: Path
    what: str


DRAWING = Needed(REQUIREMENTS.with_name("requirements-draw.txt"), "what draws a PNG")
"""What `draw.png` takes. It is a list of its own, so that someone who never draws doesn't download it."""


class PackagesMissing(Exception):
    """The packages couldn't be installed. The message says why, in words for a person."""


def data_folder():
    """
    Find the folder that keeps what Whorl can make again: its packages, and the facts it has read.

    Returns
    -------
    pathlib.Path
        The plugin's own data folder, or one in the person's home when Whorl runs outside Claude Code.
    """
    given = os.environ.get("CLAUDE_PLUGIN_DATA")
    return Path(given) if given else Path.home() / ".cache" / "whorl"


def ready(tell=lambda message: None, needed=None):
    """
    Make the packages importable, installing them if this machine doesn't have them yet.

    Parameters
    ----------
    tell : collections.abc.Callable, optional
        Called with a line for the person before an install, because it takes a moment.
    needed : Needed, optional
        Which packages. By default those that read code.

    Raises
    ------
    PackagesMissing
        When they can't be installed.

    Notes
    -----
    They go in a folder of Whorl's own, named for the exact list and for this Python, so a person's other projects never
    see them and a new list never meets an old copy.
    """
    needed = needed or Needed(REQUIREMENTS, "the TypeScript reader")
    wanted = needed.file.read_bytes() + sysconfig.get_platform().encode() + sys.implementation.cache_tag.encode()
    folder = data_folder() / "packages" / hashlib.sha256(wanted).hexdigest()[:16]
    if not folder.exists():
        tell(f"getting {needed.what} ready. This happens once.")
        _install(folder, needed)
    if str(folder) not in sys.path:
        sys.path.append(str(folder))


def _install(folder, needed):
    """
    Install the packages into a folder that appears only when it is complete.

    Parameters
    ----------
    folder : pathlib.Path
        Where they go.
    needed : Needed
        Which ones.

    Raises
    ------
    PackagesMissing
        When neither pip nor uv can install them.
    """
    try:
        folder.parent.mkdir(parents=True, exist_ok=True)
        made = Path(tempfile.mkdtemp(prefix="new-", dir=folder.parent))
    except OSError as e:
        raise PackagesMissing(f"can't write to {folder.parent}: {e.strerror}") from e
    try:
        problems = [_run(command) for command in _installers(made, needed.file)]
        if all(problems):
            raise PackagesMissing(f"couldn't install {needed.what}, which needs the internet once.\n    " + "\n    ".join(problems))
        try:
            made.rename(folder)
        except OSError:
            if not folder.exists():  # when it does, another whorl made the same one a moment before
                raise
    finally:
        shutil.rmtree(made, ignore_errors=True)


def _installers(folder, wanted):
    """
    List the commands that can install the packages. Each is made only when the one before it failed.

    Parameters
    ----------
    folder : pathlib.Path
        Where the packages go.
    wanted : pathlib.Path
        The list.

    Yields
    ------
    list of str
        A command. The hashes in the list are always checked, and nothing is ever built from source.
    """
    options = ["--target", str(folder), "--require-hashes", "--only-binary", ":all:", "-r", str(wanted)]
    yield [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *options]
    if not any(folder.iterdir()):
        yield ["uv", "pip", "install", "--quiet", "--python", sys.executable, *options]


def _run(command):
    """
    Run an installer.

    Parameters
    ----------
    command : list of str
        The command.

    Returns
    -------
    str
        The last line of what went wrong, or nothing when it worked.
    """
    name = "uv" if command[0] == "uv" else "pip"
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return f"{name}: not on this machine"
    lines = done.stderr.strip().splitlines() or [f"stopped with code {done.returncode}"]
    return f"{name}: {lines[-1]}" if done.returncode else ""
