"""Read what a team wants from each rule, from ``.whorl/config.toml`` in its repo."""

import re
import tomllib
from typing import NamedTuple

from .registry import RULES
from .severity import LEVELS

PLACE = ".whorl/config.toml"
"""Where the settings are, from the top of the repo."""

WORDS = ("off", "on", *LEVELS)
"""What a rule can be set to. ``on`` keeps the rule's own level."""


class BadSettings(Exception):
    """The settings can't be used. The message says what is wrong, for the person to read."""


class Choice(NamedTuple):
    """
    What a team wants from one rule.

    Attributes
    ----------
    on : bool
        Whether it runs.
    base : str
        How bad what it finds is, before `severity.severity` weighs it.
    skip : tuple of str
        The files it leaves alone, as patterns.
    """

    on: bool
    base: str
    skip: tuple = ()

    def covers(self, file):
        """
        Tell whether the rule looks at a file.

        Parameters
        ----------
        file : str
            The file, from the top of the repo.

        Returns
        -------
        bool
            False when a pattern in ``skip`` matches it.
        """
        return not any(_pattern(skipped).fullmatch(file) for skipped in self.skip)


def read_settings(root):
    """
    Read the settings of a repo.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to Choice
        One for every rule, by id. Without a settings file, each is as the rule comes.

    Raises
    ------
    BadSettings
        When the file can't be read, or names something that doesn't exist.
    """
    return choices(read_file(root))


def read_file(root):
    """
    Read the settings file of a repo as it is.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict
        What it holds. Nothing when there is none.

    Raises
    ------
    BadSettings
        When the file can't be read.
    """
    place = root / PLACE
    try:
        return tomllib.loads(place.read_text(encoding="utf-8")) if place.exists() else {}
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise BadSettings(f"{PLACE} can't be read: {e}") from e


def choices(said):
    """
    Work out what a team wants from every rule.

    Parameters
    ----------
    said : dict
        What the settings file holds.

    Returns
    -------
    dict of str to Choice
        One for every rule, by id.

    Raises
    ------
    BadSettings
        When it names a rule, a word or a setting that doesn't exist. A typing mistake would else go unnoticed.
    """
    _known(said, ("skip", "rules", "history", "budgets"), "")
    everywhere, rules = _patterns(said, ""), said.get("rules", {})
    if not isinstance(rules, dict):
        raise BadSettings(f"{PLACE}: rules must be a section, [rules]")
    _known(rules, [rule.id for rule in RULES], "rules.")
    return {rule.id: _choice(rule, rules.get(rule.id, "on" if rule.on else "off"), everywhere) for rule in RULES}


def _choice(rule, said, everywhere):
    """
    Work out what a team wants from one rule.

    Parameters
    ----------
    rule : rule.Rule
        The rule.
    said : str or dict
        One of `WORDS`, or a section with ``severity`` and ``skip``.
    everywhere : tuple of str
        The files that every rule leaves alone.

    Returns
    -------
    Choice
        The choice.

    Raises
    ------
    BadSettings
        When it says something that doesn't exist.
    """
    name = f"rules.{rule.id}"
    section = said if isinstance(said, dict) else {"severity": said}
    _known(section, ("severity", "skip"), f"{name}.")
    word = section.get("severity", "on")
    if word not in WORDS:
        raise BadSettings(f"{PLACE}: {name} is {word!r}, and can be {', '.join(WORDS)}")
    return Choice(word != "off", word if word in LEVELS else rule.base, everywhere + _patterns(section, f"{name}."))


def _known(section, names, before):
    """
    Check that every name in a section exists.

    Parameters
    ----------
    section : dict
        The section.
    names : collections.abc.Sequence of str
        The names it can have.
    before : str
        What comes before a name, to say where it is.

    Raises
    ------
    BadSettings
        For the first one that doesn't.
    """
    for name in section:
        if name not in names:
            raise BadSettings(f"{PLACE}: there is no {before}{name}. There is {', '.join(names)}")


def _patterns(section, before):
    """
    Read a list of files to leave alone.

    Parameters
    ----------
    section : dict
        What may hold it, under ``skip``.
    before : str
        As in `_known`.

    Returns
    -------
    tuple of str
        The patterns.

    Raises
    ------
    BadSettings
        When it isn't a list of texts.
    """
    skip = section.get("skip", [])
    if not isinstance(skip, list) or not all(isinstance(pattern, str) and pattern for pattern in skip):
        raise BadSettings(f'{PLACE}: {before}skip must be a list of files or folders, such as ["src/old/"]')
    return tuple(skip)


def _pattern(skipped):
    """
    Turn a pattern into a regular expression.

    Parameters
    ----------
    skipped : str
        A path from the top of the repo. ``*`` stands for any name, ``**`` also for the folders in between. A folder
        stands for all that is in it.

    Returns
    -------
    re.Pattern
        What matches the whole path of a file.
    """
    parts = re.split(r"(\*\*/|\*\*|\*)", skipped.removeprefix("./").rstrip("/"))
    said = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}
    return re.compile("".join(said.get(part, re.escape(part)) for part in parts) + "(?:/.*)?", re.DOTALL)
