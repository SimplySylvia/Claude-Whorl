"""Write a picture of a change as an SVG: two halves with the same places, and what moved in colour."""

import json
from html import escape
from pathlib import Path

from .columns import WIDE, draw_columns
from .places import cut_down, places
from .text import plain, width, wrap
from .wires import Box, route
from .words import SAID, left_out

TOKENS = Path(__file__).resolve().parents[3] / "viewer" / "src" / "design" / "tokens.json"
"""The design system's colours. A picture is always dark, with a ground of its own, so it reads on a light page and a dark one."""

FONT = {"400": "Urbanist", "600": "Urbanist", "mono": "Atkinson Hyperlegible Mono ExtraLight"}
"""What each face is called in its file."""

SIDE_BY_SIDE = 1120
"""How wide both halves may be to stand beside each other. Wider ones go below each other, since GitHub makes a wide picture small."""

EDGE, GAP, SPACE, LEAST = 52, 76, 42, 420
"""The margin of a half, the space between two columns and between two rows, and the least width of a half, in pixels."""

INK = {"before": ("border-danger", "text-danger", "bg-danger"), "after": ("fill-accent", "text-accent", "bg-accent")}
"""The colours of each half: the line, the words and the ground of its heading."""

LEGEND = {"before": "goes away or changes", "after": "new or changed"}
"""What the colour of each half means."""

ALONE = "What is new"
"""The heading when there is one half only."""


class Canvas:
    """
    An SVG that is being written.

    Attributes
    ----------
    parts : list of str
        What is on it so far.
    """

    def __init__(self):
        said = json.loads(TOKENS.read_text(encoding="utf-8"))["color"]["tokens"]
        self.colors = {one["name"]: one["value"] if isinstance(one["value"], str) else one["value"]["dark"] for one in said}
        self.parts = []

    def rect(self, box, fill, line="", thick=1.0, round_=0):
        """
        Draw a rectangle.

        Parameters
        ----------
        box : wires.Box
            Where.
        fill : str
            The name of its colour.
        line : str, optional
            The name of the colour around it.
        thick : float, optional
            How thick that line is.
        round_ : float, optional
            The radius of its corners.
        """
        around = f' stroke="{self.colors[line]}" stroke-width="{thick:g}"' if line else ""
        x, y, w, h = (f"{side:g}" for side in box)
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{round_:g}" fill="{self.colors[fill]}"{around}/>')

    def text(self, x, y, words, size, fill, face="400", anchor="start"):
        """
        Write a line.

        Parameters
        ----------
        x, y : float
            Where it stands, on the line under the letters.
        words : str
            The words.
        size : float
            The size of the letters.
        fill : str
            The name of its colour.
        face : str, optional
            As `text.width` takes it.
        anchor : str, optional
            Which end is at ``x``: ``start``, ``middle`` or ``end``.
        """
        weight = face if face != "mono" else "400"
        self.parts.append(
            f'<text x="{x:g}" y="{y:g}" font-family="{FONT[face]}" font-weight="{weight}" font-size="{size:g}"'
            f' fill="{self.colors[fill]}" text-anchor="{anchor}">{escape(plain(words))}</text>'
        )

    def line(self, corners, color, thick):
        """
        Draw a wire with round corners and an arrow at its end.

        Parameters
        ----------
        corners : list of tuple of (float, float)
            Its points.
        color : str
            The name of its colour.
        thick : float
            How thick it is.
        """
        ink, way = self.colors[color], [f"M{corners[0][0]:g} {corners[0][1]:g}"]
        for before, at, after in zip(corners, corners[1:], corners[2:], strict=False):
            start, end = _towards(at, before, 8), _towards(at, after, 8)
            way.append(f"L{start[0]:g} {start[1]:g}Q{at[0]:g} {at[1]:g} {end[0]:g} {end[1]:g}")
        last, tip = corners[-2], corners[-1]
        foot = _towards(tip, last, 8)
        side = (0, 4.5) if foot[0] != tip[0] else (4.5, 0)
        way.append(f"L{foot[0]:g} {foot[1]:g}")
        self.parts.append(f'<path d="{"".join(way)}" fill="none" stroke="{ink}" stroke-width="{thick:g}"/>')
        points = [tip, (foot[0] + side[0], foot[1] + side[1]), (foot[0] - side[0], foot[1] - side[1])]
        self.parts.append(f'<path d="M{"L".join(f"{x:g} {y:g}" for x, y in points)}Z" fill="{ink}"/>')

    def whole(self, w, h):
        """
        Finish it.

        Parameters
        ----------
        w, h : float
            Its size.

        Returns
        -------
        str
            The SVG.
        """
        head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}">'
        return "\n".join([head, *self.parts, "</svg>\n"])


def _towards(at, to, far):
    """
    Go some way from a corner to the next point.

    Parameters
    ----------
    at, to : tuple of (float, float)
        The corner and the point. They are on one line.
    far : float
        How far. At most half of the way.

    Returns
    -------
    tuple of (float, float)
        The point there.
    """
    long = abs(to[0] - at[0]) + abs(to[1] - at[1])
    part = min(far, long / 2) / long if long else 0
    return at[0] + (to[0] - at[0]) * part, at[1] + (to[1] - at[1]) * part


def draw(both, titles, foot, proof=()):
    """
    Draw a picture before and after a change, or only after it when nothing went away.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    titles : dict of str to str
        The words above it: ``title``, ``before`` and ``after``.
    foot : str
        The words at the bottom right: the file and the two commits.
    proof : list of proof.Column, optional
        What goes below the picture. Nothing by default.

    Returns
    -------
    str
        The SVG. It depends on what is given alone.
    """
    names = cut_down(both)
    at = places(both, names)
    columns = 1 + max(column for column, _ in at.values())
    wide = 176 if columns < 3 else 148
    texts = {name: _texts(step, wide) for name, step in both.steps.items() if name in at}
    inner = columns * wide + (columns - 1) * GAP + 2 * EDGE
    half = max(inner, LEAST)
    sides = both.sides
    beside = len(sides) == 2 and 2 * half + 1 <= SIDE_BY_SIDE
    half = max(half, WIDE) if proof and not beside else half
    canvas, whole = Canvas(), 2 * half + 1 if beside else half
    title = wrap(titles["title"], 18, whole - 48, "600")
    heads = {side: wrap(titles[side], 14, half - 48) for side in sides}
    top, head = 30 + 24 * len(title), 44 + 19 * max(len(lines) for lines in heads.values())
    rows = {side: _heights(both, at, texts, () if beside else (side,)) for side in sides}
    bodies = {side: sum(tall.values()) + (len(tall) - 1) * SPACE + 2 * EDGE for side, tall in rows.items()}
    legend = LEGEND if len(sides) == 2 else {"after": "new"}
    lines = _foot_lines(whole, foot, left_out(both, names), legend)
    below = top + (head + bodies["after"] if beside else len(sides) * head + sum(bodies.values()))
    whole_height = below + draw_columns(None, proof, below, whole) + 48 + 20 * len(lines)
    canvas.rect(Box(0, 0, whole, whole_height), "surface-0")
    for number, line in enumerate(title):
        canvas.text(24, 36 + 24 * number, line, 18, "text-primary", "600")
    for number, side in enumerate(sides):
        x, y = (number * (half + 1), top) if beside else (0, top + (head + bodies["before"] if number else 0))
        canvas.rect(Box(x, y, half, head), INK[side][2])
        canvas.text(x + 24, y + 26, side.capitalize() if len(sides) == 2 else ALONE, 15, INK[side][1], "600")
        for line, words in enumerate(heads[side]):
            canvas.text(x + 24, y + 48 + 19 * line, words, 14, "text-primary")
        _half(canvas, both, side, at, texts, (x + (half - inner) / 2, y + head, wide, rows[side]))
        canvas.rect(Box(x, y, half, 1), "border-strong")
    if beside:
        canvas.rect(Box(half, top, 1, head + bodies["after"]), "border-strong")
    draw_columns(canvas, proof, below, whole)
    _foot(canvas, (whole, whole_height), foot, lines, legend)
    return canvas.whole(whole, whole_height)


def _texts(step, wide):
    """
    Break the words of a box into lines.

    Parameters
    ----------
    step : changed.Step
        The box.
    wide : float
        Its width.

    Returns
    -------
    dict of str to tuple of (list of str, list of str)
        Its label and the line below, for each half that has it.
    """
    boxes = {side: getattr(step, side) for side in INK}
    return {
        side: (wrap(box["label"], 14, wide - 24, "600"), wrap(box.get("sub", ""), 11, wide - 24, "mono"))
        for side, box in boxes.items()
        if box
    }


def _tall(texts, how):
    """
    Measure how high a box is.

    Parameters
    ----------
    texts : dict of str to tuple of (list of str, list of str)
        Its words, from `_texts`.
    how : str
        What became of it.

    Returns
    -------
    float
        Enough for the half that has more, with a line for what became of it when it isn't the same.
    """
    return max(18 * len(label) + 15 * (len(sub) + (how != "same")) for label, sub in texts.values()) + 22


def _heights(both, at, texts, sides):
    """
    Measure the rows.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    at : dict of str to tuple of (int, int)
        The column and row of each step.
    texts : dict of str to dict
        The words of each step, from `_texts`.
    sides : tuple of str
        The half to measure. Both when empty: halves beside each other have the same rows, so that a box stands where it stood.

    Returns
    -------
    dict of int to float
        The height of each row that has a box, from the top.
    """
    rows = {}
    for name, (_, row) in at.items():
        if all(getattr(both.steps[name], side) for side in sides):
            rows[row] = max(rows.get(row, 0), _tall(texts[name], both.steps[name].how))
    return dict(sorted(rows.items()))


def _half(canvas, both, side, at, texts, room):
    """
    Draw the boxes and wires of one half.

    Parameters
    ----------
    canvas : Canvas
        Where to.
    both : changed.Both
        The picture before and after.
    side : str
        ``before`` or ``after``.
    at : dict of str to tuple of (int, int)
        The column and row of each step.
    texts : dict of str to dict
        The words of each step, from `_texts`.
    room : tuple of (float, float, float, dict of int to float)
        The corner of the half, the width of a box and the height of each row.
    """
    x, y, wide, rows = room
    columns = [
        (x + EDGE + column * (wide + GAP), x + EDGE + column * (wide + GAP) + wide)
        for column in range(1 + max(c for c, _ in at.values()))
    ]
    spans, down = {}, y + EDGE
    for row, tall in rows.items():
        spans[row] = down, down + tall
        down += tall + SPACE
    boxes = {
        name: Box(columns[column][0], spans[row][0], wide, spans[row][1] - spans[row][0])
        for name, (column, row) in at.items()
        if getattr(both.steps[name], side)
    }
    apart = "gone" if side == "before" else "new"
    wires = sorted(
        (wire for wire, how in both.wires.items() if how in ("same", apart) and wire[0] in boxes and wire[1] in boxes),
        key=lambda wire: (
            at[wire[1]][1] <= at[wire[0]][1],
            abs(at[wire[1]][1] - at[wire[0]][1]),
            at[wire[0]],
            at[wire[1]],
            wire[2],
        ),
    )
    edges = [(columns[0][0] - EDGE, columns[0][0] - EDGE), *columns, (columns[-1][1] + EDGE, columns[-1][1] + EDGE)]
    ends = [(y, y), *spans.values(), (down - SPACE + EDGE, down - SPACE + EDGE)]
    ways = route(boxes, wires, edges, ends, "down" if both.kind == "loop" else "right")
    drawn = sorted(zip(wires, ways, strict=True), key=lambda one: both.wires[one[0]] == apart)
    for wire, way in drawn:
        moved = both.wires[wire] == apart
        canvas.line(way, INK[side][0] if moved else "border-strong", 2.2 if moved else 1.4)
    for name, box in boxes.items():
        step = both.steps[name]
        word = getattr(step, side).get("fate") or SAID.get(step.how, "")
        _box(canvas, box, word, side, texts[name][side])
    pills = list(boxes.values())
    for wire, way in drawn:
        if wire[2]:
            pills.append(
                _pill(
                    canvas, wire[2], way, pills, (edges[0][0] + 6, edges[-1][0] - 6), INK[side] if both.wires[wire] == apart else ()
                )
            )


def _box(canvas, box, word, side, texts):
    """
    Draw a box.

    Parameters
    ----------
    canvas : Canvas
        Where to.
    box : wires.Box
        Its place.
    word : str
        What became of it. Empty when it is the same.
    side : str
        The half it is in.
    texts : tuple of (list of str, list of str)
        Its words.
    """
    ink = INK[side] if word else ()
    canvas.rect(box, "surface-2" if ink else "surface-1", ink[0] if ink else "border-strong", 2 if ink else 1, 10)
    y = box.y + 24
    for line in texts[0]:
        canvas.text(box.x + 12, y, line, 14, "text-primary", "600")
        y += 18
    for line in texts[1]:
        canvas.text(box.x + 12, y - 1, line, 11, "text-secondary", "mono")
        y += 15
    if ink:
        canvas.text(box.x + 12, y, word, 12, ink[1], "600")


def _pill(canvas, words, way, others, room, ink):
    """
    Write what a wire says, on the longest stretch with room for it.

    Parameters
    ----------
    canvas : Canvas
        Where to.
    words : str
        The words.
    way : list of tuple of (float, float)
        The wire.
    others : list of wires.Box
        What is there already.
    room : tuple of (float, float)
        Where the half starts and ends.
    ink : tuple of str
        The colours of the half when the wire is new or goes away, else empty.

    Returns
    -------
    wires.Box
        Where it is now.
    """
    wide, places_ = width(words, 11, "mono") + 14, []
    for (ax, ay), (bx, by) in zip(way, way[1:], strict=False):
        for part in (0.5, 0.35, 0.65, 0.2, 0.8):
            left = min(max(ax + (bx - ax) * part - wide / 2, room[0]), room[1] - wide)
            spot = Box(left, ay + (by - ay) * part - 9, wide, 18)
            hit = sum(_overlap(spot, other) for other in others)
            places_.append((round(hit, 3), -abs(bx - ax) - abs(by - ay), len(places_), spot))
    spot = min(places_)[3]
    canvas.rect(spot, "surface-3", ink[0] if ink else "border-strong", 1, 9)
    canvas.text(spot.x + wide / 2, spot.y + 13, words, 11, ink[1] if ink else "text-secondary", "mono", "middle")
    return spot


def _overlap(one, other):
    """
    Measure how much of two boxes is in the same place.

    Parameters
    ----------
    one, other : wires.Box
        The boxes.

    Returns
    -------
    float
        The area.
    """
    across = min(one.x + one.w, other.x + other.w) - max(one.x, other.x)
    down = min(one.y + one.h, other.y + other.h) - max(one.y, other.y)
    return max(across, 0) * max(down, 0)


def _foot_lines(whole, foot, note, legend):
    """
    Say what is written below the picture on lines of its own.

    Parameters
    ----------
    whole : float
        The width of the picture.
    foot : str
        The file and the commits.
    note : str
        What isn't drawn, or nothing.
    legend : dict of str to str
        What each colour means.

    Returns
    -------
    list of tuple of (str, float, str)
        Each line with its size and face. The file is among them when there is no room for it beside the colours.
    """
    lines = [(line, 12, "400") for line in wrap(note, 12, whole - 48)] if note else []
    colors = sum(52 + width(words, 12) for words in legend.values())
    if width(foot, 11, "mono") > whole - 48 - colors:
        lines += [(line, 11, "mono") for line in wrap(foot, 11, whole - 48, "mono")]
    return lines


def _foot(canvas, size, foot, lines, legend):
    """
    Write what the colours mean, and which code it is.

    Parameters
    ----------
    canvas : Canvas
        Where to.
    size : tuple of (float, float)
        The size of the picture.
    foot : str
        The file and the commits.
    lines : list of tuple of (str, float, str)
        What has lines of its own, from `_foot_lines`.
    legend : dict of str to str
        What each colour means.
    """
    whole, high = size
    top = high - 48 - 20 * len(lines)
    canvas.rect(Box(0, top, whole, 1), "border-strong")
    for number, (line, tall, face) in enumerate(lines):
        canvas.text(24, top + 26 + 20 * number, line, tall, "text-secondary", face)
    x = 24
    for side, words in legend.items():
        canvas.rect(Box(x, high - 25, 22, 3), INK[side][0], round_=1.5)
        canvas.text(x + 30, high - 19, words, 12, "text-secondary")
        x += 52 + width(words, 12)
    if not any(face == "mono" for _, _, face in lines):
        canvas.text(whole - 24, high - 19, foot, 11, "text-secondary", "mono", "end")
