"""Where boxes and wires go in a picture of a change, and what it says."""

import re

import pytest
from draw.test_changed import maps_of

from whorl_core.draw.changed import pair
from whorl_core.draw.places import MOST, cut_down, places
from whorl_core.draw.png import png
from whorl_core.draw.svg import draw
from whorl_core.draw.wires import Box, route
from whorl_core.draw.words import alt_text, left_out

TITLES = {"title": "pay()", "before": "The same charge twice", "after": "Charged once"}


def names(*labels):
    """
    Name boxes by their own words.

    Parameters
    ----------
    *labels : str
        The words.

    Returns
    -------
    list of tuple of (str, str)
        What `maps_of` takes.
    """
    return [(label, label) for label in labels]


def test_what_stayed_stands_where_it_stood_and_nothing_shares_a_place():
    both = pair(
        maps_of(names("pay()", "open", "charge", "close"), names("pay()", "open", "look up", "charge", "tell", "close")), "fn-1"
    )
    at = places(both, cut_down(both))
    for side in ("before", "after"):
        taken = [at[name] for name, step in both.steps.items() if getattr(step, side)]
        assert len(set(taken)) == len(taken)
    assert at["open"][1] < at["look up"][1] < at["charge"][1] < at["tell"][1] < at["close"][1]


def test_a_big_change_is_cut_to_what_moved_and_its_neighbours():
    many = [f"{word} {number}" for number in range(10) for word in ("open", "read")]
    both = pair(maps_of(names("pay()", *many), names("pay()", *many[:12], "charge the card", *many[12:])), "fn-1")
    kept = cut_down(both)
    assert len(kept) <= MOST and {"pay()", many[11], "charge the card", many[12]} <= set(kept)
    assert left_out(both, kept) == f"Not drawn: {len(both.steps) - len(kept)} steps that stay the same"


def test_a_wire_goes_around_a_box_and_ends_at_a_side():
    boxes = {name: Box(50, y, 100, 40) for name, y in (("a", 50), ("b", 150), ("c", 250))}
    columns, rows = [(0, 0), (50, 150), (200, 200)], [(0, 0), (50, 90), (150, 190), (250, 290), (340, 340)]
    ways = route(boxes, [("a", "b", ""), ("a", "c", "")], columns, rows, "down")
    assert ways[0] == [(100, 90), (100, 150)]
    for (x, y), (to_x, to_y) in zip(ways[1], ways[1][1:], strict=False):
        assert x == to_x or y == to_y
        assert not (min(x, to_x) < 150 and max(x, to_x) > 50 and min(y, to_y) < 190 and max(y, to_y) > 150), "it runs through b"


def test_no_name_is_cut_and_all_of_it_is_in_the_picture():
    long = "this.exchangeRateDataService.toCurrencyAtDateWithFallback"
    both = pair(maps_of(names("pay()", "open"), names("pay()", "open", long)), "fn-1")
    svg = draw(both, TITLES, "src/pay.ts · 1234567 to 89abcde")
    words = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    assert long in "".join(words) and {"Before", "After", "Charged once", "new"} <= set(words)
    wide, high = (float(re.search(rf'{side}="([\d.]+)"', svg)[1]) for side in ("width", "height"))
    for x, y, w, h in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg):
        assert float(x) + float(w) <= wide and float(y) + float(h) <= high


def test_a_long_path_has_a_line_of_its_own():
    both = pair(maps_of(names("pay()", "open"), names("pay()", "close")), "fn-1")
    foot = "/".join(["packages"] * 14) + "/pay.ts · 1234567 to 89abcde"
    svg = draw(both, TITLES, foot)
    path = [(float(y), words) for y, words in re.findall(r'<text x="24" y="([\d.]+)"[^>]*Mono[^>]*>([^<]*)</text>', svg)]
    legend = re.search(r'y="([\d.]+)"[^>]*>goes away or changes', svg)
    assert "".join(words for _, words in path).replace(" ", "") == foot.replace(" ", "") and max(y for y, _ in path) < float(
        legend[1]
    )


def test_words_from_the_code_cannot_break_the_picture():
    both = pair(maps_of(names("pay()", "a < b && c"), names("pay()", '</text><script>"')), "fn-1")
    svg = draw(both, TITLES, "")
    assert "<script" not in svg and "a &lt; b &amp;&amp; c" in svg


def test_the_same_change_gives_the_same_bytes():
    both = pair(maps_of(names("pay()", "open"), names("pay()", "open", "close")), "fn-1")
    first, second = (png(draw(both, TITLES, "")) for _ in range(2))
    assert first == second and first.startswith(b"\x89PNG")


@pytest.mark.parametrize(("half", "said"), [("Before", "open; charge (goes away)"), ("After", "open; look up (new)")])
def test_the_alt_text_says_what_changes(half, said):
    both = pair(maps_of(names("open", "charge"), names("open", "look up")), "fn-1")
    assert f"{half}: {TITLES[half.lower()]}. The steps are {said}." in alt_text(both, cut_down(both), TITLES)
