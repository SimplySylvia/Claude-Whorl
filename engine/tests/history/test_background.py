"""The history fills in by itself: how far, for how long, and what happens at a new commit."""

import time
from types import SimpleNamespace

import pytest
from rebuild import read_stops

from whorl_core.__main__ import main
from whorl_core.history import background, copy
from whorl_core.rules.settings import BadSettings, read_settings

CODE = "export function add(one) {\n  return check(one)\n}\n"


@pytest.fixture
def commit(git, write, monkeypatch):
    """
    Make commits in the test's repo, without giving way to other programs.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.
    monkeypatch : pytest.MonkeyPatch
        Puts things back after the test.

    Returns
    -------
    collections.abc.Callable
        Takes a title, which a new file is called by too.
    """
    monkeypatch.setattr(background, "_give_way", lambda: None)

    def run(title):
        """
        Make one.

        Parameters
        ----------
        title : str
            Its title.
        """
        write({f"src/{title}.ts": CODE})
        git("add", "src")
        git("commit", "--quiet", "--message", title)

    return run


def titles(git):
    """
    List the commits that can be looked at.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.

    Returns
    -------
    list of str
        Their titles, the newest first.
    """
    return [stop["title"] for stop in read_stops(git.root)["stops"]]


def test_opening_the_map_starts_it_and_does_not_wait(git, commit, monkeypatch):
    for title in ("one", "two", "three"):
        commit(title)
    assert main(["export", str(git.root)]) == 0
    monkeypatch.setenv(background.SWITCH, "")
    assert main(["open", "--no-browser", "--folder", str(git.root / ".whorl")]) == 0
    until = time.monotonic() + 60
    stops = git.root / ".whorl/history/stops.js"
    while not stops.exists() or read_stops(git.root)["start"] == "filling":
        assert time.monotonic() < until
        time.sleep(0.05)
    assert titles(git) == ["three", "two", "one"]


@pytest.mark.parametrize("off", ["switch", "settings", "sample"])
def test_it_can_be_turned_off(git, commit, write, monkeypatch, off):
    commit("one")
    assert main(["export", str(git.root)]) == 0
    monkeypatch.setenv(background.SWITCH, "off" if off == "switch" else "")
    if off == "settings":
        write({".whorl/config.toml": "[history]\ncommits = 0\n"})
    nothing = SimpleNamespace(DEVNULL=None, CREATE_NO_WINDOW=0, Popen=lambda *words, **options: pytest.fail("it was started"))
    monkeypatch.setattr(background, "subprocess", nothing)
    sample = ["--sample"] if off == "sample" else []
    assert main(["open", "--no-browser", "--folder", str(git.root / ".whorl"), *sample]) == 0


def test_a_new_commit_goes_first(git, commit, monkeypatch):
    for title in ("one", "two", "three"):
        commit(title)
    real, walks = background.fill, []

    def fill(root, most):
        """
        Commit in the middle of the first walk.

        Parameters
        ----------
        root : pathlib.Path
            The top of the repo.
        most : int
            How many commits to go back.

        Yields
        ------
        tuple
            What the real one yields.
        """
        walks.append(0)
        for told in real(root, most):
            if len(walks) == 1 and not walks[0]:
                commit("four")
            walks[-1] += 1
            yield told

    monkeypatch.setattr(background, "fill", fill)
    background.work(git.root, 300)
    assert walks[0] == 1 and len(walks) == 2
    assert titles(git) == ["four", "three", "two", "one"]


def test_it_stops_when_the_time_is_up(git, commit):
    for title in ("one", "two", "three"):
        commit(title)
    background.work(git.root, 300, longest=0)
    assert (read_stops(git.root)["start"], titles(git)) == ("filling", ["three", "two"])
    background.work(git.root, 300)
    assert titles(git) == ["three", "two", "one"]


def test_a_copy_that_was_left_behind_goes_away(git, commit, monkeypatch, tmp_path):
    monkeypatch.setattr(copy.tempfile, "gettempdir", lambda: str(tmp_path))
    commit("one")
    commit("two")
    left, other = tmp_path / "whorl-left", tmp_path / "other"
    note = git.root / ".whorl/history/copy.txt"
    note.parent.mkdir(parents=True)
    for folder in (left, other):
        (folder / "inside").mkdir(parents=True)
        note.write_text(str(folder))
        with copy.hidden_copy(git.root, note) as made:
            assert note.read_text() == str(made.parent)
        assert not note.exists() and not made.exists()
    assert not left.exists() and other.exists()


def test_the_settings_say_how_far(git, write, monkeypatch):
    monkeypatch.setenv(background.SWITCH, "")
    assert background.wanted(git.root) == 300
    write({".whorl/config.toml": '[history]\ncommits = 40\n\n[rules]\nWH004 = "off"\n'})
    assert background.wanted(git.root) == 40
    assert not read_settings(git.root)["WH004"].on
    for wrong in ("[history]\ncommits = -1\n", "[history]\ncommits = true\n", "[history]\ncommit = 4\n", "history = 4\n"):
        write({".whorl/config.toml": wrong})
        with pytest.raises(BadSettings, match="history"):
            background.wanted(git.root)
        assert not background.start(git.root)
