"""Which time limits WH044 reads in the code, and how long it takes them to be."""

import pytest

from looking import saw


@pytest.mark.parametrize(("code", "ms"), [
    ("fetch(url, { signal: AbortSignal.timeout(5_000) })", [5000]),
    ("setTimeout(() => control.abort(), 60 * 1000)", [60000]),
    ("setTimeout(() => save(), 60 * 1000)", []),
    ("client.get(url, { timeout: LONGEST })", [120000]),
    ("client.get(url, { timeout: LONGEST * factor })", []),
    ("client.get(url, { timeout: other })", []),
    ("fetch(url, { signal: AbortSignal.timeout(ms) })", []),
])  # fmt: skip
def test_it_reads_numbers_that_the_file_says(code, ms):
    head = "const MINUTE = 60e3\nexport const LONGEST = 2 * MINUTE\nlet other = 5\n"
    assert [clue["ms"] for clue in saw("WH044", f"{head}export function f(url, ms, factor) {{ {code} }}")] == ms
