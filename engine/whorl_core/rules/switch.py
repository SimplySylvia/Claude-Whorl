"""Turn a rule on or off in a repo's settings file, and leave the rest of the file as it is."""

import re
import tomllib

from ..own_folder import make_own_folder
from .registry import RULES
from .settings import PLACE, BadSettings, choices, read_settings

START = """# What Whorl looks for in this repo. Commit it, so the whole team gets the same.
# A rule can be "off", "on", or how bad it is to you: "info", "low", "med" or "high".

[rules]
"""
"""What a new settings file holds."""


def switch(root, rule, word):
    """
    Set one rule.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    rule : str
        The rule's id, in capitals or not.
    word : str
        One of `settings.WORDS`.

    Raises
    ------
    BadSettings
        When there is no such rule, when the file is broken, or when the rule has a section of its own there, which only the
        person should change.
    """
    rule = next((known.id for known in RULES if known.id.lower() == rule.lower()), None)
    if rule is None:
        raise BadSettings(f"There is no such rule. There is {', '.join(known.id for known in RULES)}")
    read_settings(root)
    place = root / PLACE
    before = place.read_text(encoding="utf-8") if place.exists() else START
    said = tomllib.loads(before).get("rules", {})
    if isinstance(said.get(rule), dict):
        raise BadSettings(f'{rule} has more than one setting in {PLACE}. Write severity = "{word}" there')
    after = _with(before, rule, word, rule in said)
    wanted = {**tomllib.loads(before), "rules": {**said, rule: word}}
    if not _says(after, wanted):
        raise BadSettings(f'{PLACE} is written in a way Whorl can\'t change. Write {rule} = "{word}" under [rules]')
    choices(wanted)
    make_own_folder(place.parent)
    place.write_text(after, encoding="utf-8")


def _says(text, wanted):
    """
    Tell whether the text of a file holds what it should.

    Parameters
    ----------
    text : str
        The file.
    wanted : dict
        What it should hold.

    Returns
    -------
    bool
        False also when it can't be read.
    """
    try:
        return tomllib.loads(text) == wanted
    except tomllib.TOMLDecodeError:
        return False


def _with(before, rule, word, there):
    """
    Write a setting into the text of the file.

    Parameters
    ----------
    before : str
        The file.
    rule : str
        The rule's id.
    word : str
        What to set it to.
    there : bool
        Whether the file already sets it.

    Returns
    -------
    str
        The file with the setting. A note at the end of the line stays.
    """
    if there:
        return re.sub(rf"(?m)^(\s*{rule}\s*=\s*)(\"[^\"\n]*\"|'[^'\n]*')", rf'\g<1>"{word}"', before, count=1)
    line = f'{rule} = "{word}"\n'
    head = re.search(r"(?m)^[ \t]*\[rules\][^\n]*(\n|\Z)", before)
    if head is None:
        return f"{before.rstrip()}\n\n[rules]\n{line}".lstrip()
    start = before[: head.end()]
    return start + ("" if start.endswith("\n") else "\n") + line + before[head.end() :]
