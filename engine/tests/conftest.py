"""Let the tests import the engine, which is run by path and never installed, and give them a cache of their own."""

import json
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
    Keep packages and facts out of the home of the person who runs the tests, and start nothing in the background.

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
    os.environ["WHORL_HISTORY"] = "off"  # no test leaves a process behind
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


@pytest.fixture
def commit(git, write):
    """
    Make commits in the test's repo.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes a title and what each file holds.
    """

    def run(title, files):
        """
        Make one.

        Parameters
        ----------
        title : str
            Its title.
        files : dict of str to (str or None)
            As `write` takes them.
        """
        write(files)
        git("add", "--all")
        git("commit", "--quiet", "--message", title)

    return run


@pytest.fixture
def ask(git, write):
    """
    Map a repo and ask about it.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes a tool's name and its arguments. Gives whether it failed, and the text.
    """
    from serving import CODE
    from whorl_core.__main__ import main
    from whorl_core.serve.protocol import Server
    from whorl_core.serve.tool import Map
    from whorl_core.serve.tools import TOOLS

    write(CODE)
    assert main(["map", str(git.root)]) == 0
    server = Server(TOOLS, Map(git.root, print), "1.0.0")

    def run(name, **given):
        """
        Ask one tool.

        Parameters
        ----------
        name : str
            The tool.
        **given : object
            Its arguments.

        Returns
        -------
        tuple of (bool, str)
            Whether it failed, and what it says.
        """
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": given}}
        result = server.reply(json.dumps(call).encode())["result"]
        return result["isError"], result["content"][0]["text"]

    return run


@pytest.fixture
def listed(git, write):
    """
    List the entries of some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives a line for each entry: the method, the path, the names of its functions, and
        those of what runs before them.
    """

    from whorl_core.entries.find import entries
    from whorl_core.store.update import update

    def run(files):
        """
        Map the code and list its entries.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        list of str
            The lines.
        """
        write({"package.json": "{}", **files})
        db = update(git.root, print).db
        names = dict(db.execute("SELECT id, name FROM nodes"))
        lines = []
        for entry in entries(db):
            before = f" after {' '.join(names[node] for node in entry.before)}" if entry.before else ""
            what = [entry.method, entry.path] if entry.kind == "route" else [entry.kind, entry.path, entry.method]
            lines.append(f"{' '.join(part for part in what if part)} runs {' '.join(names[node] for node in entry.runs)}{before}")
        db.close()
        return lines

    return run
