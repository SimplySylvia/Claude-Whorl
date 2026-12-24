"""What each loop is for, and which functions lead back to themselves."""

import pytest

from whorl_core.facts import extract
from whorl_core.join.loops import is_async, kind_of
from whorl_core.join.recursion import circles


@pytest.mark.parametrize(
    ("code", "kind", "waits"),
    [
        ("for (const a of b) c(a)", "iteration", False),
        ("for (let i = 0; i < 9; i++) await c(i)", "iteration", True),
        ("for (;;) { try { return await a() } catch { await sleep(9) } }", "retry", True),
        ("for (let attempt = 0; attempt < 3; attempt++) { try { const r = await a(); if (r.ok) break } catch {} }", "retry", True),
        ("for (const a of b) { try { await c(a) } catch (e) { log(e) } }", "iteration", True),
        ("while (queue.length) { try { if (stop) return; run() } catch (e) { log(e) } }", "other", False),
        ("while (cursor) { cursor = (await list(cursor)).next }", "pagination", True),
        ("while (true) { const r = await list(); if (!r.hasMore) break }", "pagination", True),
        ("for (let page = 1; page <= pages; page++) await draw(page)", "iteration", True),
        ("while (cursor < end) cursor++", "other", False),
        ("while (!done) { await sleep(100) }", "poll", True),
        ("while (!done) { await new Promise(r => setTimeout(r, 100)) }", "poll", True),
        ("for (const tab of tabs) { await tab.click(); await sleep(1) }", "iteration", True),
        ("while (a) { for (const b of c) await b() }", "other", True),
    ],
)
def test_a_loop_has_a_kind(code, kind, waits):
    facts = extract(f"async function f() {{ {code} }}".encode(), "ts")["functions"]
    inner = [call["to"] for name, function in facts.items() if name.startswith("f/") for call in function["calls"]]
    assert (kind_of(facts["f"], 0, inner), is_async(facts["f"], 0)) == (kind, waits)


@pytest.mark.parametrize(
    ("calls", "found"),
    [
        ({"a": ["b"], "b": []}, []),
        ({"a": ["a", "b"], "b": []}, [["a"]]),
        ({"c": ["a"], "a": ["b"], "b": ["c"]}, [["a", "b", "c"]]),
        ({"a": ["b", "c"], "b": ["c"], "c": ["a"]}, [["a", "c"]]),
        ({"a": ["b"], "b": ["a", "c"], "c": ["d"], "d": ["c"]}, [["a", "b"], ["c", "d"]]),
        ({str(i): [str(i + 1)] for i in range(5000)}, []),
    ],
)
def test_circles(calls, found):
    assert circles(calls) == found
