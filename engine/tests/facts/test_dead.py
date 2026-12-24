"""Which code in a loop can never run."""

import pytest

from whorl_core.facts import extract


def dead(body):
    """
    List the code in a loop that nothing leads to.

    Parameters
    ----------
    body : str
        What is in the loop.

    Returns
    -------
    list of tuple of (str, str)
        Why it can't run, and the code.
    """
    functions = extract(f"function f(b) {{ for (const a of b) {{ {body} }} }}".encode(), "ts")["functions"]
    return [(code["why"], code["text"]) for code in functions["f"]["loops"][0]["dead"]]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("return; g(); h()", [("after", "g();")]),
        ("if (a) { break; const c = 1 } g()", [("after", "const c = 1")]),
        ("return; let c", []),
        ("return; interface C {}", []),
        ("try { return } finally { g() }", []),
        ("try { return } finally { g() } h()", [("after", "h()")]),
        ("for (;;) { return; g() }", []),
        ("b.map(() => { return; g() })", []),
    ],
)
def test_code_after_a_way_out(body, expected):
    """What an inner loop holds is told with that loop, and what a function holds isn't told."""
    assert dead(body) == expected


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ("false", ["g();"]),
        ("!1", ["g();"]),
        ("a && (b && false)", ["g();"]),
        ("a || true", ["h()"]),
        ("true && a", []),
        ("false || a", []),
        ("a", []),
    ],
)
def test_a_condition_that_always_says_the_same(condition, expected):
    assert [code for _, code in dead(f"if ({condition}) g(); else h()")] == expected
