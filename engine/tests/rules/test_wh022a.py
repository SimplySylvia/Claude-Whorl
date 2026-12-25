"""Reading work that nothing waits for in code that can't be parsed."""

from whorl_core.facts import extract
from whorl_core.rules.registry import LOOKS

BROKEN = """async function run(a: string, b: string): Promise<void> {
  a: string,
  b: number,
  const marker = out.indexOf("\0RESULT\0");"""
"""Code that the parser leaves an ``async`` over from, outside every function."""


def test_a_loose_async_in_a_broken_file_is_no_function():
    assert extract(BROKEN.encode(), "ts", {"WH022a": LOOKS["WH022a"]})["broken"]
