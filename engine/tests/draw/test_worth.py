"""Which changes are worth a picture, the picture as Mermaid, and the tool that Claude asks."""

import re

import pytest
from draw.test_changed import LIMIT, RETRY, TOP

from whorl_core.draw.ask import CantDraw, Wanted, answer
from whorl_core.serve.draw import TOOL

CALLER = """import { capture } from './pay'
export async function buy(order) {
  for (const one of order.lines) {
    await capture(one)
    await stock.take(one)
  }
  return capture(order)
}
"""


def test_a_renamed_function_is_no_change(git, commit):
    commit("one", {"src/pay.ts": TOP + RETRY, "src/buy.ts": CALLER})
    commit("two", {
        "src/pay.ts": (TOP + RETRY).replace("capture", "takePayment"),
        "src/buy.ts": CALLER.replace("capture", "takePayment"),
    })  # fmt: skip
    said = answer(git.root, "HEAD~1", Wanted())
    assert "Worth" not in said and "buy()" not in said


def test_a_loop_that_ends_in_another_way(git, commit):
    commit("one", {"src/buy.ts": CALLER})
    commit("two", {"src/buy.ts": CALLER.replace("    await stock", "    if (one.gone) break\n    await stock")})
    lines = answer(git.root, "HEAD~1", Wanted()).splitlines()
    assert lines[0].startswith("Worth a picture") and lines[1].endswith("): it ends in another way")


def test_another_text_in_a_call_is_told_in_words(git, commit):
    commit("one", {"src/buy.ts": CALLER})
    commit("two", {"src/buy.ts": CALLER.replace("take(one)", "take(one, 2)")})
    lines = answer(git.root, "HEAD~1", Wanted()).splitlines()
    assert lines[0].endswith("needs a picture.") and lines[1] == "Smaller changes, which words can tell:"


def test_mermaid_has_the_same_boxes_and_no_sign_of_its_own(git, commit):
    commit("one", {"src/pay.ts": TOP + RETRY})
    commit("two", {"src/pay.ts": TOP + LIMIT})
    said = answer(git.root, "HEAD~1", Wanted("pay.ts:3", "mermaid", "", {"title": 'Stop after "five" tries'}))
    fence, code, after = re.fullmatch(r"(```mermaid)\n(.+)\n```\n(.+)", said, re.DOTALL).groups()
    assert fence and after.startswith('Stop after "five" tries, before and after')
    assert 'title: "Stop after \\"five\\" tries"' in code
    assert '["for (turn #60;= 5)<br/>L3<br/>changed"]:::afterMoved' in code and "before ~~~ after" in code
    for label in re.findall(r'\["(.*?)"\]', code):
        assert not re.search(r'["`{}|<>]', label.replace("<br/>", ""))


def test_claude_asks_the_same(git, commit, ask):
    git("add", "--all")
    git("commit", "--quiet", "--message", "shop")
    commit("more", {"src/pay.ts": TOP + RETRY})
    commit("limit", {"src/pay.ts": TOP + LIMIT})
    failed, said = ask("draw", compare="HEAD~1")
    id = re.search(r"\((lp-\w+)\)", said)[1]
    assert not failed and said == answer(git.root, "HEAD~1", Wanted())
    failed, said = ask("draw", compare="HEAD~1", target=id, form="png", title="Stop after five tries")
    file, words = said.splitlines()
    assert not failed and file == str(git.root / ".whorl" / "diagrams" / f"{id}.png") and words.startswith("Stop after five tries")
    failed, said = ask("draw", compare="nope")
    assert failed and "“nope”" in said
    assert not TOOL.writes, "its picture is Whorl's own, in a folder that git ignores"


def test_an_unknown_name(git, commit):
    commit("one", {"src/pay.ts": TOP + RETRY})
    commit("two", {"src/pay.ts": TOP + LIMIT})
    with pytest.raises(CantDraw, match="nothing is called “nobody”"):
        answer(git.root, "HEAD~1", Wanted("nobody"))
