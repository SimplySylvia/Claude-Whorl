"""``whorl draw``, run as a person would run it."""

import pytest
from draw.test_changed import LIMIT, RETRY, TOP

from whorl_core.__main__ import main


@pytest.fixture
def changed(git, commit, monkeypatch):
    """
    Make a repo whose newest commit gives a retry a limit, and go there.

    Parameters
    ----------
    git, commit : collections.abc.Callable
        The repo, and what makes commits in it.
    monkeypatch : pytest.MonkeyPatch
        Puts the folder back.

    Returns
    -------
    pathlib.Path
        The repo's folder.
    """
    commit("one", {"src/pay.ts": TOP + RETRY, "src/rest.ts": "export function rest() {\n  return sweep()\n}\n"})
    commit("two", {"src/pay.ts": TOP + LIMIT, "src/new.ts": "export function fresh() {\n  return sweep()\n}\n"})
    monkeypatch.chdir(git.root)
    return git.root


def test_it_lists_what_changed(changed, capsys):
    assert main(["draw", "--compare", "HEAD~1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("Worth a picture since") and "src/pay.ts:3" in lines[1] and "capture()" in lines[2]
    assert lines[1].endswith("Whorl finds something else in it") and len(lines) == 3


def test_without_a_branch_it_takes_the_main_one(changed, git, capsys):
    git("branch", "-M", "work")
    assert main(["draw"]) == 1 and "no branch called main or master" in capsys.readouterr().err
    git("branch", "main", "HEAD~1")
    assert main(["draw"]) == 0 and "capture()" in capsys.readouterr().out


def test_the_same_commits_give_the_same_file(changed, capsys):
    assert main(["draw", "pay.ts:3", "--compare", "HEAD~1", "--png"]) == 0
    said = capsys.readouterr().out.splitlines()
    (file,) = (changed / ".whorl" / "diagrams").iterdir()
    first = file.read_bytes()
    assert said[0] == str(file) and "Before: Whorl finds: Retry with no limit" in said[1]
    assert main(["draw", "pay.ts:3", "--compare", "HEAD~1", "--png", "out/again.png", "--title", "Stop after five tries"]) == 0
    assert "Stop after five tries, before and after" in capsys.readouterr().out
    assert main(["draw", "pay.ts:3", "--compare", "HEAD~1", "--png"]) == 0
    assert file.read_bytes() == first != (changed / "out/again.png").read_bytes()


def test_a_new_function_has_one_half(changed, capsys):
    assert main(["draw", "fresh", "--compare", "HEAD~1"]) == 0
    assert capsys.readouterr().out == "fresh(), in src/new.ts. All of it is new. The steps are fresh() (new).\n"


@pytest.mark.parametrize(
    ("words", "said"),
    [
        (["capture", "--compare", "nope"], "no commit that “nope” and this branch share"),
        (["nobody", "--compare", "HEAD~1"], "nothing is called “nobody”"),
        (["rest", "--compare", "HEAD~1"], "rest() looks the same since"),
    ],
)
def test_it_says_why_there_is_no_picture(changed, capsys, words, said):
    assert main(["draw", *words]) == 1
    assert said in capsys.readouterr().err
