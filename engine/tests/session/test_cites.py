"""``whorl hook cite``: when the Auditor is sent back."""

import io
import json
import re
import sys
from types import SimpleNamespace

import pytest
from whorl_core.__main__ import main


@pytest.fixture
def cite(ask, git, monkeypatch, capsys):
    """
    Run the check of a report.

    Parameters
    ----------
    ask : collections.abc.Callable
        A mapped repo, to ask about.
    git : collections.abc.Callable
        That repo.
    monkeypatch : pytest.MonkeyPatch
        Stands in for what Claude Code gives a hook.
    capsys : pytest.CaptureFixture
        Reads what the hook prints.

    Returns
    -------
    collections.abc.Callable
        Takes the report, and anything else the hook is given. Gives why the Auditor is sent back, or None.
    """

    def run(words, **given):
        """
        Check one report.

        Parameters
        ----------
        words : str
            The report.
        **given : object
            More of what the hook is given.

        Returns
        -------
        str or None
            The reason.
        """
        given = {"session_id": "s", "cwd": str(git.root), "last_assistant_message": words, **given}
        capsys.readouterr()
        monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(given).encode())))
        assert main(["hook", "cite"]) == 0
        out = capsys.readouterr().out
        if not out:
            return None
        answer = json.loads(out)
        assert answer["decision"] == "block"
        return answer["reason"]

    return run


@pytest.fixture
def finding(ask):
    """
    Get the finding of the small repo.

    Parameters
    ----------
    ask : collections.abc.Callable
        Asks about it.

    Returns
    -------
    tuple of (str, str)
        Its id, and a box of it.
    """
    name = re.search(r"wh-\w+", ask("findings")[1])[0]
    return name, re.search(r"\[(\S+)\]", ask("findings", id=name)[1])[1]


def test_a_report_about_what_was_explained_passes(ask, cite, finding):
    """Also with a box, a block around it and a line that goes on."""
    name, box = finding
    assert not ask("post_triage", finding=name, explanation="Each order waits.", cites=[box], agent="auditor")[0]
    assert cite(f"```\nExplained: 1 of 1\n- {name}: holds, see {box}.\n  It waits for each order.\n```") is None


def test_a_finding_that_was_not_explained_is_named(cite, finding):
    """Unless the report says so."""
    assert f"{finding[0]} has no explanation yet" in cite(f"Explained: 1 of 1\n- {finding[0]}: holds")
    assert cite(f"Explained: 0 of 1\n- {finding[0]}: not explained, refused three times") is None


def test_what_is_not_on_the_map_is_named(cite):
    """A finding, a box, and a claim about nothing."""
    reason = cite("- wh-000000000000: holds\n- lp-0000000000000000#head is slow\n\nThe rest of the app looks fine.")
    assert "no finding is called wh-000000000000" in reason
    assert "no box is called lp-0000000000000000#head" in reason
    assert 'names no finding: "The rest of the app looks fine."' in reason


def test_it_is_sent_back_once_and_never_after_a_hand_back(cite, tmp_path):
    """After a hand-back the agent is over, so nothing could be corrected."""
    assert cite("All fine.", stop_hook_active=True) is None
    talk = tmp_path / "talk.jsonl"
    used = [{"message": {"content": [{"type": "tool_use", "name": name}]}} for name in ("Read", "SubagentHandback")]
    talk.write_text("\n".join(json.dumps(one) for one in used))
    assert cite("All fine.", agent_transcript_path=str(talk)) is None
    talk.write_text(json.dumps(used[0]))
    assert cite("All fine.", agent_transcript_path=str(talk))
