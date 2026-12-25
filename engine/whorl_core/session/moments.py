"""What Whorl does when a session starts, a file is edited, a turn ends and the Auditor is done."""

import json
import time
from pathlib import Path

from ..rules.dismissed import read_dismissed
from ..rules.run import check
from ..rules.settings import read_settings
from ..source.files import repo_root
from ..store.update import update
from .cites import MOST, problems
from .compare import compare, short
from .memory import Memory
from .words import about_edit, about_map, about_session

SLOW_S = 2
"""When the rules take longer than this, an edit doesn't wait for them. The end of the turn still says what is new."""


def start(given):
    """
    Say that there is a map, without looking at it, since the person's first message waits for this.

    Parameters
    ----------
    given : dict
        What Claude Code tells a hook.

    Returns
    -------
    dict
        The hook's answer.
    """
    look = Memory(repo_root(given["cwd"]), given["session_id"]).last_look()
    return _for_claude("SessionStart", about_map(look))


def look(given):
    """
    Remember what is found when the session starts.

    Parameters
    ----------
    given : dict
        What Claude Code tells a hook.
    """
    root = repo_root(given["cwd"])
    memory = Memory(root, given["session_id"])
    if memory.read() is None:  # a session that goes on keeps its start
        _begin(memory, *_look(root, memory))


def edit(given):
    """
    Tell Claude about a new finding in the file it edited.

    Parameters
    ----------
    given : dict
        What Claude Code tells a hook.

    Returns
    -------
    dict or None
        The hook's answer. None when there is nothing new, or when it isn't known yet what the session started with.
    """
    file = Path(given["tool_input"]["file_path"])
    file = (file if file.is_absolute() else Path(given["cwd"]) / file).resolve()
    root = repo_root(file.parent)
    memory = Memory(root, given["session_id"])
    kept = memory.read()
    if kept is None or memory.last_look().get("seconds", 0) > SLOW_S:
        return None
    found, now = _look(root, memory)
    here = file.relative_to(root.resolve()).as_posix()
    new, _ = compare(kept["before"] + kept["told"], now, found["rules"])
    new = [one for one in new if one["at"].rpartition(":")[0] == here]
    if not new:
        return None
    memory.write({**kept, "told": kept["told"] + new})
    return _for_claude("PostToolUse", about_edit(new, {name: rule["limits"] for name, rule in found["rules"].items()}))


def stop(given):
    """
    Tell the person what changed since the session started, when that isn't what they were told last.

    Parameters
    ----------
    given : dict
        What Claude Code tells a hook.

    Returns
    -------
    dict or None
        The hook's answer. It never keeps the turn from ending.
    """
    root = repo_root(given["cwd"])
    memory = Memory(root, given["session_id"])
    kept = memory.read()
    found, now = _look(root, memory, kept and kept["graph_rev"])
    if found is None:
        return None
    if kept is None:
        _begin(memory, found, now)
        return None
    new, gone = compare(kept["before"], now, found["rules"])
    said = [sorted([one["rule"], one["place"]] for one in ones) for ones in (new, gone)]
    memory.write({**kept, "said": said, "graph_rev": found["graph_rev"]})
    return None if said == kept["said"] else {"systemMessage": about_session(new, gone)}


def cite(given):
    """
    Send the Auditor back once when its report names something that isn't on the map.

    Parameters
    ----------
    given : dict
        What Claude Code tells a hook.

    Returns
    -------
    dict or None
        The hook's answer. None when all is well, when it was sent back before, and when it handed its report over in a way
        that ended it for good.
    """
    if given.get("stop_hook_active") or _handed_over(given.get("agent_transcript_path")):
        return None
    root = repo_root(given["cwd"])
    db = update(root, lambda line: None).db
    try:
        found = check(db, read_settings(root), read_dismissed(root))["findings"]
        wrong = problems(db, found, given["last_assistant_message"])
    finally:
        db.close()
    if not wrong:
        return None
    more = [f"- and {len(wrong) - MOST} more"] if len(wrong) > MOST else []
    listed = "\n".join([*(f"- {one}" for one in wrong[:MOST]), *more])
    return {"decision": "block", "reason": f"Whorl can't check all of your report:\n{listed}\nCorrect it and give the whole report again."}


def _handed_over(transcript):
    """
    Tell whether an agent ended with a hand-back, after which it can't go on.

    Parameters
    ----------
    transcript : str or None
        Where its conversation is.

    Returns
    -------
    bool
        Whether that was the last tool it used.
    """
    if not transcript or not Path(transcript).is_file():
        return False
    last = None
    for line in Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines():
        if '"tool_use"' in line:
            content = json.loads(line).get("message", {}).get("content")
            names = [part["name"] for part in content or () if isinstance(part, dict) and part.get("type") == "tool_use"]
            last = names[-1] if names else last
    return last == "SubagentHandback"


def _look(root, memory, seen=None):
    """
    Bring the map up to date and run the rules.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    memory : memory.Memory
        Where to note how the look went.
    seen : str, optional
        The map that was looked at before.

    Returns
    -------
    found : dict or None
        What findings.json holds. None when the map is still the one in `seen`.
    now : list of dict or None
        Its findings, from `compare.short`.
    """
    db = update(root, lambda line: None).db
    try:
        if seen and db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone() == (seen,):
            return None, None
        began = time.perf_counter()
        found = check(db, read_settings(root), read_dismissed(root))
    finally:
        db.close()
    took = time.perf_counter() - began
    now = [short(one) for one in found["findings"]]
    bad = [one["severity"] for one in now if one["told"]]
    memory.keep_look({"high": bad.count("high"), "med": bad.count("med"), "seconds": round(took, 2)})
    return found, now


def _begin(memory, found, now):
    """
    Remember a look as the session's start.

    Parameters
    ----------
    memory : memory.Memory
        The session.
    found : dict
        What findings.json holds.
    now : list of dict
        Its findings, from `compare.short`.
    """
    memory.write({"before": now, "told": [], "said": [[], []], "graph_rev": found["graph_rev"]})


def _for_claude(event, words):
    """
    Make an answer that Claude reads.

    Parameters
    ----------
    event : str
        The hook's event.
    words : str
        What to say.

    Returns
    -------
    dict
        The hook's answer.
    """
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": words}}
