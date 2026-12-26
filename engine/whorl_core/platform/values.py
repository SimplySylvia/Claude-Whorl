"""Values from files that deploy an app: what is written there, and what only the cloud knows."""

import json
import re
from dataclasses import dataclass
from typing import NamedTuple

HOLE = re.compile(r"\ue000(\d+)\ue001")
"""What stands in a text for a part that isn't known, while the rest is read as JSON."""


class Ref(NamedTuple):
    """
    A value of something that is deployed.

    Attributes
    ----------
    address : str
        What it belongs to, as Terraform writes it: ``module.api.aws_ecs_service.this["web"]``.
    path : str
        Which of its values, as in ``arn``. Empty for all of it.
    """

    address: str
    path: str = ""


@dataclass(frozen=True)
class Unknown:
    """
    A value that the files don't give.

    Attributes
    ----------
    refs : frozenset of Ref
        What it is made from.
    options : tuple
        What it may be, when a condition that can't be decided chooses between them.
    """

    refs: frozenset = frozenset()
    options: tuple = ()


@dataclass(frozen=True)
class Text:
    """
    A text of which some parts aren't known.

    Attributes
    ----------
    parts : tuple
        Its parts in order. One that isn't a str is an `Unknown` or a list or dict.
    """

    parts: tuple


class Config(dict):
    """
    The settings of one block, by name. A block inside it is a list with a Config for each.

    Parameters
    ----------
    at : tuple of (str, int)
        The file and the line where the block begins.

    Attributes
    ----------
    lines : dict of str to tuple of (str, int)
        The file and the line where each is written.
    """

    def __init__(self, at):
        super().__init__()
        self.lines = {}
        self.at = at


def refs(value):
    """
    List all that a value is made from.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    set of Ref
        Also what is in lists, dicts, texts and options.
    """
    if isinstance(value, Unknown):
        return set(value.refs).union(*map(refs, value.options))
    if isinstance(value, Text):
        return set().union(*map(refs, value.parts))
    if isinstance(value, dict):
        return set().union(*map(refs, value.values()), *map(refs, value))
    if isinstance(value, (list, tuple)):
        return set().union(*map(refs, value))
    return set()


def is_known(value):
    """
    Tell whether a value has no part that isn't known.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    bool
        Whether all of it is written in the files.
    """
    if isinstance(value, (Unknown, Text)):
        return False
    if isinstance(value, dict):
        return all(map(is_known, value.values()))
    return all(map(is_known, value)) if isinstance(value, list) else True


def join(parts):
    """
    Put a text together.

    Parameters
    ----------
    parts : list
        Its parts.

    Returns
    -------
    object
        A str when all of it is known. A single part stays what it is, so ``"${var.ports}"`` can be a list.
    """
    flat = []
    for part in parts:
        for piece in part.parts if isinstance(part, Text) else [part]:
            piece = spell(piece) if isinstance(piece, (str, bool, int, float)) and len(parts) > 1 else piece
            if flat and isinstance(piece, str) and isinstance(flat[-1], str):
                flat[-1] += piece
            elif piece != "" or not flat:
                flat.append(piece)
    flat = [piece for piece in flat if piece != ""] or [""]
    return flat[0] if len(flat) == 1 else Text(tuple(flat))


def spell(value):
    """
    Write a plain value as Terraform would in a text.

    Parameters
    ----------
    value : str or bool or int or float
        The value.

    Returns
    -------
    str
        Such as ``true`` or ``8080``.
    """
    return str(value).lower() if isinstance(value, bool) else str(value)


def known_words(value):
    """
    Read what is known of a name.

    Parameters
    ----------
    value : object
        The name.

    Returns
    -------
    str
        ``checkout`` for ``"${var.env}-checkout"``. Empty when nothing is.
    """
    if isinstance(value, Text):
        value = "-".join(part.strip("-_/. ") for part in value.parts if isinstance(part, str))
    elif isinstance(value, Unknown):
        value = next((known_words(option) for option in value.options if known_words(option)), "")
    return value.strip("-_/. ") if isinstance(value, str) else ""


def read_json(value):
    """
    Read JSON that may have unknown parts in it.

    Parameters
    ----------
    value : object
        A text. What isn't one is returned as it is, since a value that Terraform turns into JSON is kept the way it was before.

    Returns
    -------
    object
        What it says, with the unknown parts in their places. `Unknown` with all it is made from when it can't be read.
    """
    if not isinstance(value, (str, Text)):
        return value
    holes = []
    try:
        return _filled(json.loads(_as_json(value.parts if isinstance(value, Text) else (value,), holes)), holes)
    except ValueError:
        return Unknown(frozenset(refs(value)))


def _as_json(parts, holes):
    """
    Write a text with a mark for each unknown part.

    Parameters
    ----------
    parts : tuple
        The text's parts.
    holes : list
        Gets the unknown parts, in the order of their marks.

    Returns
    -------
    str
        The text. A mark outside quotes gets quotes of its own.
    """
    said, in_quotes = "", False
    for part in parts:
        if isinstance(part, str):
            in_quotes ^= len(re.findall(r'(?<!\\)(?:\\\\)*"', part)) % 2 == 1
            said += part
        else:
            holes.append(part)
            mark = f"\ue000{len(holes) - 1}\ue001"
            said += mark if in_quotes else f'"{mark}"'
    return said


def _filled(value, holes):
    """
    Put the unknown parts back.

    Parameters
    ----------
    value : object
        What the JSON says.
    holes : list
        The parts.

    Returns
    -------
    object
        The same, with a part in place of each mark.
    """
    if isinstance(value, dict):
        return {key: _filled(one, holes) for key, one in value.items()}
    if isinstance(value, list):
        return [_filled(one, holes) for one in value]
    if isinstance(value, str) and HOLE.search(value):
        pieces = HOLE.split(value)
        return join([holes[int(piece)] if at % 2 else piece for at, piece in enumerate(pieces)])
    return value
