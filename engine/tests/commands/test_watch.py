"""``whorl watch`` updates the page after a commit, and leaves it alone otherwise."""

import json
import threading

import pytest

from whorl_core.__main__ import main
from whorl_core.commands import watch


@pytest.fixture
def commit(git, write):
    """
    Commit some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes the commit's title and what each file holds, by path.
    """

    def run(title, files):
        """
        Write the files and commit them.

        Parameters
        ----------
        title : str
            The commit's title.
        files : dict of str to (str or None)
            What each holds, by path.
        """
        write(files)
        git("add", "src")
        git("commit", "--allow-empty", "-m", title)

    return run


def newest(git):
    """
    Read what the page looks at to see whether there is something new.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.

    Returns
    -------
    dict
        What newest.js says.
    """
    return json.loads((git.root / ".whorl/view/newest.js").read_text().partition("=")[2].removesuffix(";\n"))


def test_once_updates_a_page_that_shows_another_commit(git, commit, capsys):
    commit("Add f", {"src/a.ts": "export function f() { g() }"})
    assert main(["watch", "--once", str(git.root)]) == 0
    assert "Add f" in capsys.readouterr().out and newest(git)["number"] == 1
    assert main(["watch", "--once", str(git.root)]) == 0
    assert capsys.readouterr().out == "" and newest(git)["number"] == 1
    commit("Add h", {"src/a.ts": "export function f() { g() }\nexport function h() { f() }"})
    assert main(["watch", "--once", str(git.root)]) == 0
    assert newest(git)["number"] == 2
    change = (git.root / ".whorl/view/changes/2.js").read_text()
    assert '"title":"Add h"' in change and '"files":1' in change


def test_once_says_when_a_commit_cant_be_mapped(git, commit, capsys):
    commit("Nothing", {"src/a.txt": "words"})
    assert main(["watch", "--once", str(git.root)]) == 1
    assert "no TypeScript or Python code" in capsys.readouterr().err


def test_a_folder_outside_a_repo_is_refused(tmp_path, capsys):
    assert main(["watch", str(tmp_path)]) == 1
    assert "not a git repository" in capsys.readouterr().err


def test_watching_goes_on_past_a_commit_that_cant_be_mapped(git, commit, monkeypatch, capsys):
    steps = iter([
        lambda: commit("Broken", {"src/a.ts": None}),
        lambda: commit("Mended", {"src/a.ts": "export function g() { h() }"}),
    ])

    def sleep(_):
        """
        Commit in place of waiting, and stop when there is nothing left to commit.

        Parameters
        ----------
        _ : float
            How long to wait.
        """
        step = next(steps, None)
        if not step:
            raise KeyboardInterrupt
        step()

    monkeypatch.setattr(watch.time, "sleep", sleep)
    commit("First", {"src/a.ts": "export function f() { g() }"})
    assert main(["watch", str(git.root)]) == 0
    said = capsys.readouterr()
    assert [line.split("  ")[1] for line in said.out.splitlines()[1:]] == ["First", "Mended"]
    assert said.err.count("no TypeScript or Python code") == 1


def test_two_at_once_write_one_change(git, commit):
    commit("One", {"src/a.ts": "export function f() { g() }"})
    main(["watch", "--once", str(git.root)])
    commit("Two", {"src/a.ts": "export function f() { h() }"})
    both = [threading.Thread(target=main, args=(["watch", "--once", str(git.root)],)) for _ in range(2)]
    for one in both:
        one.start()
    for one in both:
        one.join()
    assert newest(git)["number"] == 2
