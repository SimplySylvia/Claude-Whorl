"""Where a loop changes the list it goes over."""

import pytest
from looking import saw


def sure(body, head="for (const a of b)"):
    """
    List how sure each change in a loop is.

    Parameters
    ----------
    body : str
        What is in the loop.
    head : str, optional
        How it starts. It goes over ``b``.

    Returns
    -------
    list of bool
        One for each change.
    """
    seen = saw("WH003", f"function f(b) {{ {head} {{ {body} }} }}")
    return [change["sure"] for clue in seen for change in clue["changes"]]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("b.shift()", [True]),
        ("b.splice(b.indexOf(a), 1)", [True]),
        ("b.splice(g(), 1)", [False]),
        ("b.splice(0, 0)", []),
        ("b.splice(0, 1, a)", []),
        ("b.push(a)", []),
        ("b.shift(); break", []),
        ("switch (a) { case 1: b.shift(); break }", [True]),
        ("if (a) { b.shift() } return", []),
        ("if (a) { b.shift(); continue } return", [True]),
    ],
)
def test_a_change_counts_when_the_loop_goes_on(body, expected):
    assert sure(body) == expected


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        ("for (let i = 0; i < b.length; i++)", [True]),
        ("for (let i = 0; i < b.length; i += 1)", [True]),
        ("for (let i = b.length; i > 0; i--)", []),
        ("for (const i in b)", []),
        ("for (const [i] of b.entries())", [True]),
        ("for (const i of b.slice())", []),
    ],
)
def test_only_a_loop_from_the_front_of_the_list_itself_counts(head, expected):
    assert sure("b.splice(i, 1)", head) == expected
