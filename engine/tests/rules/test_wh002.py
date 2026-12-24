"""Which loops have a condition that nothing can change."""

import pytest
from looking import saw


@pytest.mark.parametrize(
    ("code", "names"),
    [
        ("function f(a, b) { while (a && !b) g() }", ["a", "b"]),
        ("function f(rows) { const n = rows.length; for (let i = 0; i < n;) g(i, n) }", ["i", "n"]),
        ("function f(a) { while (a) { const h = (a) => { a = 1 } } }", ["a"]),
        ("function f(a) { while (a) { let a = g(); a = 2 } }", ["a"]),
    ],
)
def test_a_condition_that_stays_the_same(code, names):
    """Another variable with the same name doesn't count as a change."""
    assert saw("WH002", code) == [{"fixed": names}]


@pytest.mark.parametrize(
    "code",
    [
        "function f(a) { while (a) { a = g() } }",
        "function f(a) { while (a) { ({ a } = g()) } }",
        "function f(a) { while (a) { for (a of g()) h() } }",
        "function f(a) { h(() => a++); while (a) g() }",
        "function f(a, b) { while (a < b) g(a) }",
        "function f(a) { while (a()) g() }",
        "function f(a) { while (a.b) g() }",
        "import { a } from './a'\nfunction f() { while (a) g() }",
        "function f(a) { while (true) g() }",
        "function f(a) { for (const b of a) g() }",
    ],
)
def test_a_condition_that_may_change(code):
    """Nothing is said when it can't be sure."""
    assert saw("WH002", code) == []
