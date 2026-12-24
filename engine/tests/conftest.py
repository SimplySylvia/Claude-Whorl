"""Let the tests import the engine, which is run by path and never installed, and give them a cache of their own."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]


@pytest.fixture(scope="session", autouse=True)
def plugin_data(tmp_path_factory):
    """
    Keep packages and facts out of the home of the person who runs the tests.

    Parameters
    ----------
    tmp_path_factory : pytest.TempPathFactory
        Makes folders that last for the whole run.

    Yields
    ------
    pathlib.Path
        The folder, with the packages in it.
    """
    from whorl_core import packages

    before, folder = os.environ.get("CLAUDE_PLUGIN_DATA"), tmp_path_factory.mktemp("plugin-data")
    os.environ["CLAUDE_PLUGIN_DATA"] = str(folder)
    packages.ready()
    yield folder
    if before is None:
        del os.environ["CLAUDE_PLUGIN_DATA"]
    else:
        os.environ["CLAUDE_PLUGIN_DATA"] = before


@pytest.fixture
def write(git):
    """
    Write files in the test's repo.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by its path. None takes the file away.
    """

    def run(files):
        """
        Write the files.

        Parameters
        ----------
        files : dict of str to (str or None)
            What each holds, by path.
        """
        for path, text in files.items():
            place = git.root / path
            place.parent.mkdir(parents=True, exist_ok=True)
            place.unlink(missing_ok=True) if text is None else place.write_text(text)

    return run


@pytest.fixture
def git(tmp_path):
    """
    Make an empty git repo, in a folder with a space in its name as many have.

    Parameters
    ----------
    tmp_path : pathlib.Path
        A folder pytest makes for the test.

    Returns
    -------
    collections.abc.Callable
        Runs git in the repo with the words it is given. Its ``root`` is the repo's folder.
    """
    root = tmp_path / "my app"
    root.mkdir()

    def run(*words):
        """
        Run git in the repo.

        Parameters
        ----------
        *words : str
            The words after ``git``.
        """
        who = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "-C", str(root), *who, *words], check=True, capture_output=True)

    run("init", "--quiet")
    run.root = root.resolve()
    return run
