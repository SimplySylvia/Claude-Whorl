"""``whorl dismiss`` and ``whorl restore``, run as a person would run them."""

import json
import re

import pytest

from whorl_core.__main__ import main

STEPS = "\n".join(f"    stepNumber{number}()" for number in range(9))
LOOP = f"export function f() {{\n  while (true) {{\n{STEPS}\n    last()\n  }}\n}}\n"
"""Code that WH001 fires on, with a change at the end that is far past what a box on the map can say."""


@pytest.fixture
def whorl(git, capsys):
    """
    Run a command in the repo.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.
    capsys : pytest.CaptureFixture
        What is printed.

    Returns
    -------
    collections.abc.Callable
        Takes the words after ``whorl``. Gives the exit code and all that was printed.
    """
    git("config", "user.name", "Ada")

    def run(command, *words):
        """
        Run it.

        Parameters
        ----------
        command : str
            The command.
        *words : str
            What comes after it.

        Returns
        -------
        tuple of (int, str)
            The exit code and what was printed.
        """
        where = ["--repo", str(git.root)] if command in ("dismiss", "restore") else [str(git.root)]
        code = main([command, *words, *where])
        said = capsys.readouterr()
        return code, said.out + said.err

    return run


def only(said):
    """
    Find the one finding's id in what was printed.

    Parameters
    ----------
    said : str
        The words.

    Returns
    -------
    str
        The id.
    """
    [found] = re.findall(r"wh-[0-9a-f]{12}", said)
    return found


def test_a_dismissed_finding_stays_away_until_its_loop_changes(whorl, write, git):
    write({"a.ts": LOOP})
    finding = only(whorl("check")[1])
    assert whorl("dismiss", finding, "--reason", "intended", "--note", "a worker")[0] == 0
    kept = json.loads((git.root / ".whorl" / "dismissed.json").read_text())[finding]
    assert (kept["rule"], kept["at"], kept["reason"], kept["note"], kept["by"]) == ("WH001", "a.ts", "intended", "a worker", "Ada")

    write({"a.ts": f"// moved down\n\n{LOOP}"})
    assert "0 findings" in (said := whorl("check")[1]) and "(1 dismissed)" in said
    assert "Dismissed by Ada: Intended. a worker" in whorl("check", "--all")[1]

    write({"a.ts": LOOP.replace("last()", "another()")})
    said = whorl("check")[1]
    assert "1 finding from" in said
    assert "Dismissed before by Ada as Intended (a worker), and the loop's code has changed since." in said


def test_a_dismissal_can_be_taken_back(whorl, write):
    write({"a.ts": LOOP})
    finding = only(whorl("check")[1])
    whorl("dismiss", finding, "--reason", "false-positive")
    assert "WH001  High    Loop with no reachable exit  (1 false positive)" in whorl("rules")[1]
    assert whorl("restore", finding)[0] == 0
    assert "1 finding from" in whorl("check")[1]
    assert whorl("restore", finding)[0] == 1


def test_what_cannot_be_dismissed(whorl, write, git):
    write({"a.ts": LOOP})
    code, said = whorl("dismiss", "wh-000000000000", "--reason", "intended")
    assert code == 1 and "no finding wh-000000000000" in said
    code, said = whorl("dismiss", only(whorl("check")[1]), "--reason", "other", "--note", " ")
    assert code == 1 and "--note" in said
    assert not (git.root / ".whorl" / "dismissed.json").exists()


@pytest.mark.parametrize("broken", ["<<<<<<< HEAD\n{}", "[]", '{"wh-1": {"rule": "WH001"}}'])
def test_a_broken_file_is_said_and_kept(whorl, write, git, broken):
    write({"a.ts": LOOP, ".whorl/dismissed.json": broken})
    code, said = whorl("check")
    assert code == 1 and "dismissed.json can't be read" in said
    assert (git.root / ".whorl" / "dismissed.json").read_text() == broken


@pytest.mark.parametrize(
    ("note", "gone"),
    [
        ('// whorl-ignore WH001: reason="a worker"', True),
        ("/* whorl-ignore WH002, WH001: a worker */", True),
        ("// whorl-ignore WH002: a worker", False),
        ("// whorl-ignore WH001", False),
        ("// whorl-ignore WH001: a worker\n", False),
    ],
)
def test_a_note_right_above_the_loop(whorl, write, note, gone):
    write({"a.ts": LOOP.replace("  while", f"  {note}\n  while")})
    said = whorl("check", "--all")[1]
    assert ("(1 dismissed)" in said) is gone
    assert ("Ignored in the code. a worker" in said) is gone


def test_a_note_that_does_nothing_is_said(whorl, write):
    write({"a.ts": "// whorl-ignore WH001\n// whorl-ignore WH999: why\n// whorl-ignore: why\n"})
    said = whorl("check")[1]
    assert "a.ts:1: whorl-ignore does nothing without a reason" in said
    assert "a.ts:2: whorl-ignore: there is no rule WH999" in said
    assert "a.ts:3: whorl-ignore: it names no rule" in said
