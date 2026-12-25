"""``whorl hook``: what is said when a session starts, a file is edited and a turn ends."""

import io
import json
import sys
from types import SimpleNamespace

import pytest
from serving import CODE
from whorl_core.__main__ import main
from whorl_core.session import moments
from whorl_core.session.memory import Memory

ENDLESS = "export function spin() {\n  let n = 0\n  while (true) {\n    n += 1\n  }\n}\n"


@pytest.fixture
def hook(git, write, monkeypatch, capsys, tmp_path):
    """
    Map a repo, and run hooks in it.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.
    monkeypatch : pytest.MonkeyPatch
        Stands in for what Claude Code gives a hook.
    capsys : pytest.CaptureFixture
        Reads what the hook prints.
    tmp_path : pathlib.Path
        Where the sessions are remembered.

    Returns
    -------
    collections.abc.Callable
        Takes the moment and the edited file. Gives what the hook answers, or None.
    """
    from whorl_core.session import memory

    monkeypatch.setattr(memory, "data_folder", lambda: tmp_path / "data")
    write(CODE)
    main(["map", str(git.root)])

    def run(moment, file=None, session="s1", code=0):
        """
        Run one hook.

        Parameters
        ----------
        moment : str
            What happened.
        file : str, optional
            The edited file.
        session : str, optional
            The session's id.
        code : int, optional
            The exit code it should have.

        Returns
        -------
        dict or None
            Its answer.
        """
        given = {"session_id": session, "cwd": str(git.root)}
        if file:
            given["tool_input"] = {"file_path": str(git.root / file)}
        capsys.readouterr()
        monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(given).encode())))
        assert main(["hook", moment]) == code
        out = capsys.readouterr().out
        return json.loads(out) if out else None

    return run


def said(answer):
    """
    Read what a hook tells Claude.

    Parameters
    ----------
    answer : dict
        The hook's answer.

    Returns
    -------
    str
        The words.
    """
    return answer["hookSpecificOutput"]["additionalContext"]


def test_a_start_names_the_map_and_what_the_last_look_found(hook):
    """The very first session has no last look."""
    assert "last look" not in said(hook("start"))
    assert hook("look") is None
    assert "0 High and 1 Medium open" in said(hook("start"))


def test_an_edit_that_brings_a_finding_is_told_once(hook, write):
    """And it says where, why, and why it might be wrong."""
    hook("look")
    write({"src/spin.ts": ENDLESS})
    words = said(hook("edit", "src/spin.ts"))
    assert "src/spin.ts:3 (WH001, wh-" in words and "Might be wrong:" in words
    assert "doesn't ask for a change" in words
    write({"src/spin.ts": ENDLESS.replace("n += 1", "n += 2")})
    assert hook("edit", "src/spin.ts") is None


def test_an_edit_says_nothing_about_known_findings_or_other_files(hook, write):
    """Moving a known one, and one that someone else brought elsewhere."""
    hook("look")
    write({"src/orders.ts": "// moved down\n" + CODE["src/orders.ts"], "src/spin.ts": ENDLESS})
    assert hook("edit", "src/orders.ts") is None


def test_an_edit_waits_for_the_start_and_is_skipped_when_the_rules_are_slow(hook, write, git):
    """The end of the turn still tells."""
    write({"src/spin.ts": ENDLESS})
    assert hook("edit", "src/spin.ts") is None
    (git.root / "src/spin.ts").unlink()
    hook("look")
    Memory(git.root, "s1").keep_look({"high": 0, "med": 1, "seconds": moments.SLOW_S + 1})
    write({"src/spin.ts": ENDLESS})
    assert hook("edit", "src/spin.ts") is None
    assert "1 new" in hook("stop")["systemMessage"]


def test_the_end_of_a_turn_tells_the_person_only_what_changed(hook, write, git):
    """It speaks when the difference is another one than last time, and never blocks."""
    hook("look")
    assert hook("stop") is None
    write({"src/spin.ts": ENDLESS})
    answer = hook("stop")
    assert list(answer) == ["systemMessage"]
    assert "1 new: High in src/spin.ts:3" in answer["systemMessage"]
    write({"src/mail.ts": CODE["src/mail.ts"] + "// a note\n"})
    assert hook("stop") is None
    write({"src/orders.ts": "export const none = 1\n"})
    assert "1 no longer found" in hook("stop")["systemMessage"]
    write(CODE)
    (git.root / "src/spin.ts").unlink()
    assert "as they were" in hook("stop")["systemMessage"]


def test_a_session_that_goes_on_keeps_its_start(hook, write):
    """Resuming it, or making its context shorter, runs the start again."""
    hook("look")
    write({"src/spin.ts": ENDLESS})
    hook("look")
    assert "1 new" in hook("stop")["systemMessage"]
    assert hook("stop", session="s2") is None


def test_a_broken_setting_or_input_is_a_failure_and_no_answer(hook, write):
    """The script around it makes that silence."""
    write({".whorl/config.toml": "not toml ["})
    assert hook("look", code=1) is None
    assert hook("edit", code=1) is None


def test_old_sessions_are_forgotten(hook, git):
    """Those that nobody came back to for a month."""
    import os

    hook("look", session="old")
    old = Memory(git.root, "old")
    os.utime(old._own, (0, 0))
    hook("look")
    assert old.read() is None
