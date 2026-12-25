"""``excerpt``: lines of code exactly as they are on disk."""

from .functions import FILE, SYMBOL, find_file, find_function
from .tool import CantAnswer, Tool

MOST = 200
"""How many lines are given at once."""


def answer(chart, file, symbol=None, first=None, last=None):
    """
    Give some code.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file : str
        The file.
    symbol : str, optional
        A function, for all of its lines.
    first, last : int, optional
        The lines, for anything else.

    Returns
    -------
    str
        The file and the lines, and then the code with nothing changed or added.
    """
    if symbol:
        one = find_function(chart, file, symbol)
        file, start, end = one.file, one.first, one.last
        start, end = first or start, last or end
    elif first:
        file, start, end = find_file(chart, file), first, last or first
    else:
        raise CantAnswer("Say which function, or which lines.")
    lines = (chart.root / file).read_bytes().decode("utf-8", "replace").split("\n")
    if start > len(lines) or end < start:
        raise CantAnswer(f"{file} has lines 1 to {len(lines)}, so {start} to {end} isn't in it.")
    end = min(end, len(lines))
    kept = min(end, start + MOST - 1)
    more = f", of {start}-{end}. Ask for the rest with first and last" if kept < end else ""
    return "\n".join([f"{file}:{start}-{kept}{more}", *(line.removesuffix("\r") for line in lines[start - 1 : kept])])


TOOL = Tool(
    "excerpt",
    "Read a function's code, or some lines of a file, exactly as they are on disk. Quote from this when you explain a finding.",
    {
        "file": FILE,
        "symbol": SYMBOL,
        "first": {"type": "integer", "minimum": 1, "description": "The first line, when you don't want a whole function."},
        "last": {"type": "integer", "minimum": 1, "description": "The last line."},
    },
    ("file",),
    answer,
)
