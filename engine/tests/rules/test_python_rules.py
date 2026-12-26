"""What the rules say about Python files."""

import pytest

from whorl_core.rules.run import check
from whorl_core.store.update import update


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("def f(q):\n  while True:\n    q.get()", ["WH001"]),
        ("async def f(q):\n  while True:\n    await q.get()", []),
        ("def f(q):\n  while True:\n    yield q.get()", []),
        ("def f(q):\n  try:\n    while True:\n      q.get()\n  except Empty:\n    pass", []),
        ("def f(q):\n  for a in q:\n    continue\n    a()", ["WH004"]),
        ("def f(q):\n  for a in q:\n    with suppress(E):\n      return a()\n    b()", []),
    ],
)
def test_rules_on_loops_work_for_python(git, write, code, found):
    write({"a.py": code})
    db = update(git.root, print).db
    assert [finding["rule"] for finding in check(db)["findings"]] == found
    db.close()
