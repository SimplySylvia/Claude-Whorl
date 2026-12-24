"""How a loop is broken into blocks."""

import pytest

from whorl_core.facts import extract


def blocks(code, number=0):
    """
    Draw a loop's blocks as text.

    Parameters
    ----------
    code : str
        Code with the loop outside any function.
    number : int, optional
        Which loop.

    Returns
    -------
    list of str
        For each block its kind, then where it can go and how.
    """
    loop = extract(f"{code}".encode(), "ts")["functions"]["<file>"]["loops"][number]
    return [" ".join([block["kind"], *(f"{to}:{how}" for to, how in block["next"])]) for block in loop["blocks"]]


@pytest.mark.parametrize(
    ("code", "drawn"),
    [
        ("for (const a of b) { c(); d() }", ["head 1:yes out:no", "step 0:back"]),
        ("while (true) { c() }", ["head 1:yes", "step 0:back"]),
        ("for (;;) c()", ["head 1:yes", "step 0:back"]),
        ("do { c() } while (d)", ["head 1:yes out:no", "step 0:back"]),
        ("while (a) {}", ["head 0:yes out:no"]),
        ("while (a) { if (b) continue; c() }", ["head 1:yes out:no", "if 2:yes 3:no", "step 0:continue", "step 0:back"]),
        ("while (a) { if (b) c(); else break }", ["head 1:yes out:no", "if 2:yes 3:no", "step 0:back", "step out:break"]),
        ("while (a) { return; c() }", ["head 1:yes out:no", "step return:return"]),
        (
            "while (a) { try { b(); break } catch (e) { c() } }",
            ["head 1:yes out:no", "try 2:next 3:error", "step out:break", "step 0:back"],
        ),
        (
            "while (a) { try { throw b } catch { c() } finally { d() } e() }",
            ["head 1:yes out:no", "try 2:next 3:error", "step 3:throw", "step 4:next", "step 5:next", "step 0:back"],
        ),
        ("while (a) { try { throw b } finally { d() } }", ["head 1:yes out:no", "try 2:next", "step throw:throw"]),
        (
            "while (a) { switch (b) { case 1: c(); case 2: d(); break; default: throw e } }",
            ["head 1:yes out:no", "switch 2:1 3:2 4:default", "step 3:next", "step 0:break", "step throw:throw"],
        ),
        (
            "o: while (a) { for (const b of c) { if (b) continue o; if (d) return } e() }",
            ["head 1:yes out:no", "loop 0:continue return:return 2:next", "step 0:back"],
        ),
        ("while (a) { const f = () => { return 1 }; f() }", ["head 1:yes out:no", "step 0:back"]),
    ],
)
def test_a_loop_becomes_blocks(code, drawn):
    assert blocks(code) == drawn


def test_leaving_an_outer_loop_leaves_this_one():
    assert blocks("o: while (a) { while (b) { break o } }", 1) == ["head 1:yes out:no", "step out:break"]


def test_a_head_says_what_it_decides_on():
    code = "for (const [k, v] of map) {} for (let i = 0; i <\n 9; i++) {} for (const k in o) {}"
    loops = extract(code.encode(), "ts")["functions"]["<file>"]["loops"]
    assert [loop["blocks"][0]["text"] for loop in loops] == ["[k, v] of map", "i < 9", "k in o"]
