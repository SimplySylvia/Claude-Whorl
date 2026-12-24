"""``whorl map``, run as a person runs it."""

import subprocess
from pathlib import Path

WHORL = Path(__file__).resolve().parents[2] / "whorl"


def whorl_map(folder):
    """
    Run the command.

    Parameters
    ----------
    folder : pathlib.Path
        The folder to map.

    Returns
    -------
    subprocess.CompletedProcess
        Its exit code and what it printed.
    """
    return subprocess.run([str(WHORL), "map", str(folder)], capture_output=True, text=True, encoding="utf-8")


def test_map_says_what_it_connected(git, write):
    write({"a.ts": "import { b } from './b'\nfor (const x of y) b(x)\nfetch(x); x.run()", "b.ts": "export function b() { b() }"})
    done = whorl_map(git.root)
    assert (done.returncode, done.stderr) == (0, "")
    lines = done.stdout.splitlines()
    assert lines[:3] == [
        "2 files, 1 function",
        "4 calls: 2 to a function here, 1 to code outside the repo, 1 unresolved",
        "2 loops: 1 iteration, 1 recursion",
    ]
    assert lines[3].startswith("  2 files worked out, 2 read")
    assert "0 files worked out, 0 read" in whorl_map(git.root).stdout


def test_map_needs_a_repo(tmp_path):
    done = whorl_map(tmp_path)
    assert done.returncode == 1 and done.stderr.startswith("whorl: not a git repository")
