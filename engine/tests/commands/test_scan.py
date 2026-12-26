"""``whorl scan`` and ``whorl facts``, run as a person runs them."""

import json
import subprocess
from pathlib import Path

WHORL = Path(__file__).resolve().parents[2] / "whorl"


def whorl(*words):
    """
    Run a command.

    Parameters
    ----------
    *words : str or pathlib.Path
        The words after ``whorl``.

    Returns
    -------
    subprocess.CompletedProcess
        Its exit code and what it printed.
    """
    return subprocess.run([str(WHORL), *map(str, words)], capture_output=True, text=True, encoding="utf-8")


def test_scan_counts_what_is_there(git):
    (git.root / "a.ts").write_text("export function a() { for (;;) b() }\nconst c = () => a()\n")
    (git.root / "half.ts").write_text("function (")
    done = whorl("scan", git.root)
    assert (done.returncode, done.stderr) == (0, "")
    assert "2 files, 2 functions, 2 calls, 1 loop\n" in done.stdout
    assert "1 file with code whorl couldn't fully read, such as half.ts" in done.stdout
    assert "2 read, 0 unchanged" in done.stdout
    assert "0 read, 2 unchanged" in whorl("scan", git.root).stdout


def test_scan_needs_a_repo(tmp_path):
    done = whorl("scan", tmp_path)
    assert done.returncode == 1 and done.stderr.startswith("whorl: not a git repository")


def test_facts_prints_one_file(tmp_path):
    (tmp_path / "a.ts").write_text("export const a = () => b()")
    done = whorl("facts", tmp_path / "a.ts")
    assert done.returncode == 0 and json.loads(done.stdout)["exports"] == {"a": "a"}


def test_facts_says_when_a_file_is_not_for_it(tmp_path):
    (tmp_path / "a.go").write_text("")
    assert "isn't a TypeScript or Python file" in whorl("facts", tmp_path / "a.go").stderr
    assert "No such file" in whorl("facts", tmp_path / "gone.ts").stderr
