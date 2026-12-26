"""Write a picture as Mermaid, for where a PNG can't be uploaded."""

import json

from .places import cut_down
from .svg import ALONE, Canvas, INK
from .words import SAID


def mermaid(both, titles):
    """
    Write a picture as a Mermaid flowchart.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    titles : dict of str to str
        The words above it: ``title``, ``before`` and ``after``.

    Returns
    -------
    str
        The same boxes, wires and words as the PNG has, without a fence around them. GitHub places the boxes itself.
    """
    names, colors = cut_down(both), Canvas().colors
    way = "TB" if both.kind == "loop" else "LR"
    lines = ["---", f"title: {json.dumps(titles['title'], ensure_ascii=False)}", "---", "flowchart TB"]
    ids = {name: f"n{at}" for at, name in enumerate(names)}
    links = []
    for side in both.sides:
        head = f"{side.capitalize()}: {titles[side]}" if len(both.sides) == 2 else f"{ALONE}: {titles[side]}"
        lines += [f"  subgraph {side}[{_quoted(head)}]", f"    direction {way}"]
        apart = "gone" if side == "before" else "new"
        for name in names:
            step = both.steps[name]
            if box := getattr(step, side):
                word = box.get("fate") or SAID.get(step.how, "")
                said = "<br/>".join(_plain(part) for part in (box["label"], box.get("sub", ""), word) if part)
                lines.append(f'    {side[0]}_{ids[name]}["{said}"]{f":::{side}Moved" if word else ""}')
        for (start, end, says), how in both.wires.items():
            if how in ("same", apart) and start in ids and end in ids:
                links.append(how == apart and side)
                lines.append(f"    {side[0]}_{ids[start]} -->{f'|{_quoted(says)}|' if says else ''} {side[0]}_{ids[end]}")
        lines.append("  end")
    if len(both.sides) == 2:
        lines.append("  before ~~~ after")
    for side in both.sides:
        ink = colors[INK[side][0]]
        ground = f"fill:{colors['surface-2']},color:{colors['text-primary']}"
        lines.append(f"  classDef {side}Moved {ground},stroke:{ink},stroke-width:2px")
        if moved := [str(at) for at, link in enumerate(links) if link == side]:
            lines.append(f"  linkStyle {','.join(moved)} stroke:{ink},stroke-width:2px")
    return "\n".join(lines)


def _plain(words):
    """
    Write words so that Mermaid reads none of them as its own.

    Parameters
    ----------
    words : str
        The words.

    Returns
    -------
    str
        The words, with what Mermaid or HTML would read as a sign written as its number.
    """
    return "".join(one if one.isalnum() or one in " .,/:-_=()·…–" or ord(one) > 127 else f"#{ord(one)};" for one in words)


def _quoted(words):
    """
    Put words in quotes.

    Parameters
    ----------
    words : str
        The words.

    Returns
    -------
    str
        A text for Mermaid.
    """
    return f'"{_plain(words)}"'
