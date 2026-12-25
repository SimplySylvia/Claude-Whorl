"""``assets/src/replay.py`` maps every commit of a repo in several orders and compares the maps."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "assets" / "src" / "replay.py"


@pytest.fixture
def replay(git, write):
    """
    Make a repo of three commits, and what replays it.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes how many commits to replay. Gives the finished process.
    """
    for number in range(3):
        write({"a.ts": f"export function f{number}() {{ for (const x of y) g(x) }}\nfunction g(x) {{ return x }}\n"})
        git("add", "a.ts")
        git("commit", "-qm", f"change {number}")
    return lambda commits: subprocess.run(
        [sys.executable, str(SCRIPT), "--commits", str(commits), str(git.root)], capture_output=True, text=True
    )


def test_maps_of_the_same_commit_are_the_same_whichever_came_before(replay):
    done = replay(3)
    assert (done.returncode, done.stdout) == (0, "3 commits, 3 different maps, 0 of 9 updates differ\n"), done.stderr


def test_it_says_so_when_the_repo_has_too_few_commits(replay):
    done = replay(4)
    assert done.returncode == 1 and "has only 3 commits" in done.stderr
