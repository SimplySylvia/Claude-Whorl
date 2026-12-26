"""Measure words and break them into lines, since an SVG does neither."""

import json
import re
from functools import cache
from pathlib import Path

FONTS = Path(__file__).resolve().parent / "fonts"
"""The fonts of the design system. No font of the computer is used, so that a picture looks the same everywhere."""

UNKNOWN = "?"
"""Stands for a character that the fonts don't have."""

SOFT = re.compile(r"(?<=[.,(/_\-])(?=\w)|(?<=[a-z])(?=[A-Z])|(?=\()")
"""Where a long name may go on in the next line."""


@cache
def _widths():
    """
    Read how wide each character is.

    Returns
    -------
    dict of str to dict of str to int
        In thousandths of the size, by the character, for the weights ``400`` and ``600`` and for ``mono``.
    """
    return json.loads((FONTS / "widths.json").read_text(encoding="utf-8"))


def plain(words):
    """
    Replace what the fonts can't show.

    Parameters
    ----------
    words : str
        The words.

    Returns
    -------
    str
        The same number of characters.
    """
    return "".join(one if one in _widths()["mono"] else UNKNOWN for one in words)


def width(words, size, face="400"):
    """
    Measure words.

    Parameters
    ----------
    words : str
        The words, on one line.
    size : float
        The size of the letters, in pixels.
    face : str, optional
        ``400``, ``600`` or ``mono``.

    Returns
    -------
    float
        How many pixels they take.
    """
    widths = _widths()[face]
    return sum(widths.get(one, 600) for one in words) * size / 1000


def wrap(words, size, room, face="400"):
    """
    Break words into lines. Nothing is ever left out.

    Parameters
    ----------
    words : str
        The words.
    size : float
        The size of the letters, in pixels.
    room : float
        How wide a line may be.
    face : str, optional
        As `width` takes it.

    Returns
    -------
    list of str
        The lines. A break goes at a space, else inside a name where a new word begins, else anywhere.
    """
    lines = [""]
    for word in plain(words).split():
        joined = f"{lines[-1]} {word}".strip()
        if width(joined, size, face) <= room:
            lines[-1] = joined
            continue
        if lines[-1]:
            lines.append("")
        for piece in SOFT.split(word) if width(word, size, face) > room else [word]:
            for part in [piece] if width(piece, size, face) <= room else piece:
                if lines[-1] and width(lines[-1] + part, size, face) > room:
                    lines.append("")
                lines[-1] += part
    return lines
