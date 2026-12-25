"""How sure WH030 is, by what the flags do."""

import pytest

from whorl_core.rules.run import check
from whorl_core.rules.settings import read_settings
from whorl_core.store.update import update

SWAPS = "setA(true); setB(false)"
"""One flag on, the other off."""


@pytest.mark.parametrize(("other", "severity"), [
    ("setA(false); setB(true)", "med"),
    ("setA(false); setB(false)", "low"),
    ("setA(true); setB(true)", None),
    (SWAPS, None),
    ("setA(false); await save(); setB(true)", None),
    ("setA(false); if (ok) return; setB(true)", None),
    ("setA(false); setB(next)", None),
])
def test_it_is_sure_only_when_the_flags_take_turns(git, write, other, severity):
    write({"a.tsx": f"""import {{ useState }} from "react"
export function Page() {{
  const [a, setA] = useState(false)
  const [b, setB] = useState(false)
  function start() {{ {SWAPS} }}
  async function stop() {{ {other} }}
  return start && stop && a
}}"""})
    db = update(git.root, print).db
    found = [finding["severity"] for finding in check(db, read_settings(git.root))["findings"] if finding["rule"] == "WH030"]
    assert found == ([severity] if severity else [])
