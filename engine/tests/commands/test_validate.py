"""``whorl validate``, run as a person runs it."""

import json
import subprocess
from pathlib import Path

from tiny_map import FINDINGS, GRAPH

ROOT = Path(__file__).resolve().parents[3]
WHORL = ROOT / "engine" / "whorl"


def run(folder, cwd=None):
    """
    Run ``whorl validate`` on a folder.

    Parameters
    ----------
    folder : pathlib.Path
        The folder.
    cwd : pathlib.Path, optional
        Where to run it from.

    Returns
    -------
    subprocess.CompletedProcess
        Its exit code and what it printed.
    """
    return subprocess.run([str(WHORL), "validate", str(folder)], capture_output=True, text=True, encoding="utf-8", cwd=cwd)


def write(folder, graph=GRAPH, findings=FINDINGS):
    """
    Write a map into a folder.

    Parameters
    ----------
    folder : pathlib.Path
        The folder.
    graph : dict, optional
        What to write as graph.json. By default, the tiny map.
    findings : dict, optional
        What to write as findings.json. By default, the tiny map's.
    """
    (folder / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    (folder / "findings.json").write_text(json.dumps(findings), encoding="utf-8")


def test_the_command_passes_a_good_folder(tmp_path):
    write(tmp_path)
    done = run(tmp_path)
    assert (done.returncode, done.stderr) == (0, "")
    assert "2 pictures, 3 boxes, 1 finding" in done.stdout


def test_the_command_fails_a_bad_folder_and_names_the_file(tmp_path):
    write(tmp_path, findings={**FINDINGS, "graph_rev": "9"})
    done = run(tmp_path)
    assert done.returncode == 1
    assert "✗ findings.json: 1 problem\n" in done.stderr


def test_a_missing_or_unreadable_file_is_a_plain_message(tmp_path):
    assert "graph.json: is missing" in run(tmp_path).stderr
    (tmp_path / "graph.json").write_text('{"a": ', encoding="utf-8")
    done = run(tmp_path)
    assert "isn't JSON" in done.stderr and "Traceback" not in done.stderr


def test_a_file_in_the_working_folder_cant_replace_a_module(tmp_path):
    write(tmp_path)
    (tmp_path / "json.py").write_text("raise SystemExit('hijacked')", encoding="utf-8")
    assert run(tmp_path, cwd=tmp_path).returncode == 0


def test_shopfront_fixture_passes():
    done = run(ROOT / "fixtures" / "shopfront")
    assert done.returncode == 0, done.stderr
    assert "22 pictures, 144 boxes, 19 findings" in done.stdout
