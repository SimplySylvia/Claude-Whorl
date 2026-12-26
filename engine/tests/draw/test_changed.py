"""Which box of one picture is which box of the other, and what became of it."""

from types import SimpleNamespace

from whorl_core.draw.changed import changed_pictures, pair
from whorl_core.draw.maps import two_maps

TOP = "import { charge, log, wait } from './gateway'\nexport async function capture(order) {\n"
RETRY = "  while (true) {\n    try {\n      return await charge(order)\n    } catch (error) {\n      log(error)\n    }\n  }\n}\n"
LIMIT = RETRY.replace("while (true)", "for (let turn = 1; turn <= 5; turn++)").replace(
    "log(error)\n", "log(error)\n      await wait(turn)\n"
)


def maps_of(before, after, moved=None):
    """
    Stand in for the maps of two commits.

    Parameters
    ----------
    before, after : list of tuple of (str, str) or None
        The boxes of the one picture there is, each a name and its label. Each leads to the next.
    moved : dict of str to str, optional
        The older id of the picture, by its newer one.

    Returns
    -------
    types.SimpleNamespace
        What `pair` needs of them.
    """

    def taken(boxes):
        """
        Make one map.

        Parameters
        ----------
        boxes : list of tuple of (str, str) or None
            As above.

        Returns
        -------
        types.SimpleNamespace
            The map.
        """
        graph = {"id": "fn-1", "kind": "function", "title": "pay()", "file": "pay.ts", "start_line": 1, "end_line": 9}
        nodes = [
            {"id": f"fn-1#{id}", "kind": "call", "label": label, "lines": [at + 1], "pos": {"x": min(at, 1), "y": at}}
            for at, (id, label) in enumerate(boxes or [])
        ]
        edges = [{"from": one["id"], "to": two["id"]} for one, two in zip(nodes, nodes[1:], strict=False)]
        picture = {"graph": graph, "nodes": nodes, "edges": edges}
        return SimpleNamespace(pictures={"fn-1": picture} if boxes else {}, findings={}, files={})

    return SimpleNamespace(before=taken(before), after=taken(after), moved=moved or {})


def how(both):
    """
    List what became of each step.

    Parameters
    ----------
    both : whorl_core.draw.changed.Both
        The pair.

    Returns
    -------
    list of str
        Its label and what became of it.
    """
    return [f"{(step.after or step.before)['label']}: {step.how}" for step in both.steps.values()]


def test_a_box_with_another_id_and_the_same_words_is_the_same():
    both = pair(maps_of([("a", "open"), ("b", "charge")], [("a", "open"), ("n", "check"), ("m", "charge")]), "fn-1")
    assert how(both) == ["open: same", "check: new", "charge: same"]
    assert sorted(both.wires.values()) == ["gone", "new", "new"]


def test_the_same_question_twice_is_paired_in_order():
    old = [("a", "if (!rate)"), ("b", "load"), ("c", "if (!rate)"), ("d", "fail")]
    new = [("z", "start"), ("c", "if (!rate)"), ("b", "load"), ("a", "if (!rate)"), ("d", "fail")]
    both = pair(maps_of(old, new), "fn-1")
    assert how(both) == ["start: new", "if (!rate): same", "load: same", "if (!rate): same", "fail: same"]
    assert set(both.wires.values()) == {"same", "new"}


def test_a_step_with_a_change_in_it_is_one_step():
    both = pair(maps_of([("a", "wait(100)"), ("b", "open")], [("x", "wait(200)"), ("b", "open")]), "fn-1")
    assert how(both) == ["wait(200): changed", "open: same"]


def test_a_new_picture_has_no_before():
    assert pair(maps_of(None, [("a", "open")]), "fn-1").before is None


def test_a_retry_that_gets_a_limit(git, commit):
    commit("one", {"src/pay.ts": TOP + RETRY, "src/pay.test.ts": TOP + RETRY, "src/rest.ts": "export const one = () => two()\n"})
    commit(
        "two", {"src/pay.ts": TOP + LIMIT, "src/pay.test.ts": TOP + LIMIT, "src/rest.ts": "\n\nexport const one = () => two()\n"}
    )
    maps = two_maps(git.root, "HEAD~1")
    changed = changed_pictures(maps)
    assert [both.after["graph"]["kind"] for _, both in changed][0] == "loop", "what Whorl finds in the loop has changed"
    assert {both.after["graph"]["file"] for _, both in changed} == {"src/pay.ts"}, "neither a test nor code that only moved"
    steps = how(changed[0][1])
    assert steps[0].endswith(": changed") and "log(error) await wait(turn): new" in steps and "return: same" in steps


def test_what_is_not_committed_and_what_is_on_the_other_branch_stay_out(git, commit, write):
    commit("one", {"src/pay.ts": TOP + RETRY})
    git("branch", "side")
    commit("two", {"src/other.ts": "export function other() {\n  return first()\n}\n"})
    git("branch", "main-line")
    git("checkout", "--quiet", "side")
    commit("three", {"src/pay.ts": TOP + LIMIT})
    write({"src/pay.ts": "export {}\n"})
    maps = two_maps(git.root, "main-line")
    assert any(both.after["graph"]["title"] == "capture()" for _, both in changed_pictures(maps))
    assert not any(one["graph"]["title"] == "other()" for one in maps.before.pictures.values())
    assert (git.root / "src/pay.ts").read_text() == "export {}\n"


def test_a_function_whose_file_moved_is_compared_with_itself(git, commit):
    rest = "export function tidy(list) {\n  for (const one of list) sweep(one)\n  return list\n}\n"
    commit("one", {"src/pay.ts": TOP + RETRY + rest})
    commit("two", {"src/pay.ts": None, "src/billing/pay.ts": TOP + LIMIT + rest})
    changed = changed_pictures(two_maps(git.root, "HEAD~1"))
    assert "capture()" in [both.after["graph"]["title"] for _, both in changed]
