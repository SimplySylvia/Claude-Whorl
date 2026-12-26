"""Draw the three columns of proof below a picture."""

from .text import wrap
from .wires import Box

PAD, WIDE = 24, 840
"""The space around a column, and how wide a picture has to be for three of them, in pixels."""

VALUE = 74
"""How wide the numbers of a check are, for each of before and after."""


class Block:
    """
    Words and shapes that go below each other, kept until their place is known.

    Parameters
    ----------
    wide : float
        How wide they may be.

    Attributes
    ----------
    high : float
        How high they are so far.
    drawn : list of tuple of (str, tuple)
        The name of each `svg.Canvas` method to call, and what to give it, as if the block were in the corner.
    """

    def __init__(self, wide):
        self.wide, self.high, self.drawn = wide, 0, []

    def write(self, words, size, fill, face="400", step=0, x=0, wide=0, anchor="start"):
        """
        Write words on as many lines as they need.

        Parameters
        ----------
        words : str
            The words.
        size : float
            The size of the letters.
        fill : str
            The name of their colour.
        face : str, optional
            As `text.width` takes it.
        step : float, optional
            How far one line is from the next. By default, half as much again as the letters.
        x : float, optional
            Where they start.
        wide : float, optional
            How wide they may be. By default, all there is.
        anchor : str, optional
            Which end is at ``x``.
        """
        step = step or round(size * 1.5)
        for line in wrap(words, size, wide or self.wide, face) if words else ():
            self.high += step
            self.drawn.append(("text", (x, self.high - step * 0.28, line, size, fill, face, anchor)))

    def bar(self, x, wide, high, fill):
        """
        Draw a bar where the block ends now, which doesn't move its end.

        Parameters
        ----------
        x, wide, high : float
            Its start and its size.
        fill : str
            The name of its colour.
        """
        self.drawn.append(("rect", (Box(x, self.high, wide, high), fill)))


def draw_columns(canvas, columns, top, whole):
    """
    Draw the columns.

    Parameters
    ----------
    canvas : svg.Canvas or None
        Where to. None only measures them.
    columns : list of proof.Column
        The columns. There can be none.
    top, whole : float
        Where they start, and how wide the picture is, which is at least `WIDE`.

    Returns
    -------
    float
        How high they are together.
    """
    if not columns:
        return 0
    wide = whole / len(columns)
    blocks = [_block(one, wide - 2 * PAD, estimate=one is columns[-1]) for one in columns]
    high, y = max(block.high for block in blocks) + 2 * PAD - 4, top + PAD - 4
    for number, block in enumerate(blocks if canvas else ()):
        x = number * wide
        if number:
            canvas.rect(Box(x, top, 1, high), "border-strong")
        for shape, (first, *rest) in block.drawn:
            if shape == "rect":
                canvas.rect(first._replace(x=x + PAD + first.x, y=y + first.y), *rest)
            else:
                canvas.text(x + PAD + first, y + rest[0], *rest[1:])
    if canvas:
        canvas.rect(Box(0, top, whole, 1), "border-strong")
    return high


def _block(column, wide, estimate):
    """
    Lay out one column.

    Parameters
    ----------
    column : proof.Column
        The column.
    wide : float
        How wide it may be.
    estimate : bool
        Whether it is the one that nothing was measured for. It has a broken line and a colour of its own.

    Returns
    -------
    Block
        What to draw.
    """
    block = Block(wide)
    block.write(column.title, 14, "text-claim" if estimate else "text-primary", "600")
    block.write(column.under, 12, "text-secondary")
    if estimate:
        block.high += 10
        for x in range(0, int(wide), 8):
            block.bar(x, min(4, wide - x), 1, "border-claim")
    block.high += 6
    block.write(column.nothing, 13, "text-secondary")
    block.write(column.big, 26, "text-primary", step=34)
    for number, line in enumerate(column.lines):
        block.write(line, 13, "text-primary" if number == 0 else "text-secondary")
        block.high += 4
    if column.share is not None:
        block.high += 4
        part = round(wide * column.share, 1)
        block.bar(0, wide, 10, "border-strong")
        block.bar(0, max(part, 2), 10, "fill-danger")
        block.high += 14
        block.write(f"{column.share:.0%} of the slowest one is this code", 12, "text-secondary")
    if column.rows:
        _table(block, column.rows)
    return block


def _table(block, rows):
    """
    Lay out what was checked.

    Parameters
    ----------
    block : Block
        Where to.
    rows : tuple of tuple of (str, str, str)
        What was checked, and what came out before and after.
    """
    both = any(before for _, before, _ in rows)
    ends = {1: block.wide - VALUE - 10, 2: block.wide}
    room = ends[1] - VALUE - 10 if both else block.wide - VALUE - 10
    for number, row in enumerate([("", "before" if both else "", "after"), *rows]):
        start, low = block.high, block.high
        for at, words in enumerate(row):
            block.high = start
            size, ink = (13, ("text-primary", "text-secondary", "text-accent")[at]) if number else (12, "text-secondary")
            face = "600" if number and at == 2 else "400"
            block.write(words, size, ink, face, 19, ends.get(at, 0), VALUE if at else room, "end" if at else "start")
            low = max(low, block.high)
        block.high = low + 5
        if number < len(rows):
            block.bar(0, block.wide, 1, "border-strong")
        block.high += 4
