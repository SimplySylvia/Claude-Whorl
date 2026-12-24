"""What is on a function's and a loop's picture, and where."""

import json
from pathlib import Path

import pytest

from whorl_core.layout.function import MOST_BOXES, MOST_ROWS, draw_function
from whorl_core.layout.loop import draw_loop
from whorl_core.store.update import update

SCHEMA = Path(__file__).resolve().parents[2] / "schema" / "graph.schema.json"

CHARGE = """import { stripe } from 'stripe'
import { log } from './log'
export async function charge(order) {
  let attempt = 0
  while (true) {
    try {
      return await stripe.charges.create(order)
    } catch (e) {
      attempt++
      log(e)
      await sleep(500)
    }
  }
}
"""

LOG = "export function log(e) { console.log(e) }"


@pytest.fixture
def draw(git, write):
    """
    Map some code and draw it.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes files and a function's name, and gives its picture. With ``loop``, it gives the picture of that loop.
    """

    def run(files, name, loop=None):
        """
        Draw one picture.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.
        name : str or None
            The function's full name. None looks for the loop in every function.
        loop : int or str, optional
            The loop's number, or ``recursion``.

        Returns
        -------
        dict
            The picture.
        """
        write(files)
        db = update(git.root, print).db
        node = db.execute("SELECT id FROM nodes WHERE name = ?", (name,)).fetchone()[0] if name else None
        if loop is None:
            return draw_function(db, node)
        which = "kind = 'recursion'" if loop == "recursion" else f"number = {loop}"
        return draw_loop(db, db.execute(f"SELECT id FROM loops WHERE {which} AND node = coalesce(?, node)", (node,)).fetchone()[0])

    return run


def boxes(picture):
    """
    Write a picture's boxes as text.

    Parameters
    ----------
    picture : dict
        The picture.

    Returns
    -------
    list of str
        The column, row and label of each.
    """
    return [f"{box['pos']['x']},{box['pos']['y']} {box['label']}" for box in picture["nodes"]]


def wires(picture):
    """
    Write a picture's wires as text.

    Parameters
    ----------
    picture : dict
        The picture.

    Returns
    -------
    list of str
        The labels at both ends of each, then its kind and its own label.
    """
    label = {box["id"]: box["label"] for box in picture["nodes"]}
    return [f"{label[w['from']]} > {label[w['to']]} {w['kind']} {w.get('label', '')}".strip() for w in picture["edges"]]


def test_a_function_has_its_loop_and_calls_in_code_order(draw):
    picture = draw({"charge.ts": CHARGE, "log.ts": LOG}, "charge")
    assert boxes(picture) == ["0,1 charge()", "1,1 while (true)", "2,0 stripe.charges.create", "2,1 log", "2,2 sleep"]
    assert picture["nodes"][1]["sub"] == "retry · L5"
    assert [box.get("tags") for box in picture["nodes"][2:]] == [["io"], None, ["wait"]]


def test_a_loop_has_the_way_back_and_the_way_out(draw):
    picture = draw({"charge.ts": CHARGE, "log.ts": LOG}, "charge", loop=0)
    assert boxes(picture)[:2] == ["0,0 enter", "1,0 while (true)"]
    assert boxes(picture)[2:] == [
        "1,1 return await stripe.charges.create(order)", "1,2 attempt++ log(e) await sleep(500)", "2,1 return",
    ]
    assert wires(picture)[2:] == [
        "return await stripe.charges.create(order) > return next",
        "return await stripe.charges.create(order) > attempt++ log(e) await sleep(500) next throws",
        "attempt++ log(e) await sleep(500) > while (true) back next turn",
    ]
    ids = [box["id"] for box in picture["nodes"]]
    assert picture["loop"]["exits"] == [ids[4]]
    assert picture["loop"]["witnesses"] == {"L3": ids[1:4]}


def test_checks_go_to_the_side_and_the_rest_runs_straight_down(draw):
    code = "function f() { for (const a of b) { if (!a) continue; if (a.bad) { fail(); break } one(a); if (a.c) two(a) } }"
    picture = draw({"a.ts": code}, "f", loop=0)
    assert boxes(picture) == [
        "0,0 enter", "1,0 for a of b", "1,1 if (!a)", "1,2 if (a.bad)", "2,3 fail(); break", "1,3 one(a)", "1,4 if (a.c)",
        "1,5 two(a)", "2,0 after the loop",
    ]
    assert "if (!a) > for a of b continue yes: continue" in wires(picture)


def test_code_handed_to_a_call_is_drawn_inside_it(draw):
    code = "import { q } from 'q'\nfunction f() { q.run(async () => { for (const a of b) await q.add(a) }) }"
    picture = draw({"a.ts": code}, "f")
    assert boxes(picture) == ["0,0 f()", "1,0 q.run", "2,0 for a of b", "3,0 q.add"]
    loop = draw({}, "f/<run>", loop=0)
    assert loop["graph"]["code_of"] == picture["graph"]["id"]
    assert picture["nodes"][2]["opens"] == [loop["graph"]["id"]]


def test_a_handler_given_at_the_top_of_a_file_is_its_own_picture(draw):
    picture = draw({"a.ts": "app.get('/', () => { for (const a of b) c(a) })"}, "<file>")
    assert boxes(picture) == ["0,0 a.ts", "1,0 app.get"]
    loop = draw({}, "<get>", loop=0)
    assert picture["nodes"][1]["same_as"] == loop["graph"]["code_of"] + "#fn"


def test_a_named_function_handed_to_a_call_is_its_own_picture(draw):
    code = "function C(useCallback, a) { const save = useCallback(() => { for (const b of a) a.c(b) }); return save }"
    picture, loop = draw({"a.ts": code}, "C"), draw({}, "C/save", loop=0)
    assert boxes(picture) == ["0,0 C()", "1,0 save()"]
    assert picture["nodes"][1]["sub"] == "useCallback · L1"
    assert picture["nodes"][1]["same_as"] == loop["graph"]["code_of"] + "#fn"


def test_a_loop_inside_a_loop_is_opened_from_the_outer_one(draw):
    code = "function f(g) { for (const a of b) for (const c of a) g(c) }"
    function, outer, inner = draw({"a.ts": code}, "f"), draw({}, "f", loop=0), draw({}, "f", loop=1)
    assert [box.get("opens") for box in function["nodes"]] == [None, [outer["graph"]["id"]], None, None]
    assert function["nodes"][2]["same_as"] == inner["nodes"][1]["id"]
    assert [box["opens"] for box in outer["nodes"] if "opens" in box] == [[inner["graph"]["id"]]]


def test_a_function_that_calls_itself(draw):
    code = "function f(a) { g(); return f(a.b) }"
    picture, circle = draw({"a.ts": code}, "f"), draw({}, "f", loop="recursion")
    assert wires(picture)[-1] == "f > f() back calls itself"
    assert picture["nodes"][0]["opens"] == [circle["graph"]["id"]]
    assert wires(circle) == ["f() > calls f() next", "calls f() > f() back back to the start"]


def test_functions_that_call_each_other(draw):
    circle = draw({"a.ts": "function f() { g() }\nfunction g() { f() }"}, None, loop="recursion")
    assert sorted(box["label"] for box in circle["nodes"]) == ["f()", "g()"]
    assert [wire["kind"] for wire in circle["edges"]] == ["next", "back"]


def test_the_same_call_twice_is_one_box(draw):
    picture = draw({"a.ts": "function f(g, h) { g(1)\ng(2)\nh() }"}, "f")
    assert boxes(picture) == ["0,0 f()", "1,0 g", "1,1 h"]
    assert (picture["nodes"][1]["sub"], picture["nodes"][1]["lines"]) == ("2 times, from L1", [1, 2])


def test_what_is_left_out_is_counted(draw):
    names = [f"h{i}" for i in range(60)]
    calls = "\n".join(f"{name}()" for name in names)
    picture = draw({"a.ts": f"function f(b, {', '.join(names)}) {{ parseInt(a)\n{calls}\nfor (const a of b) b.c(a) }}"}, "f")
    assert picture["nodes"][0]["sub"] == "a.ts:1 · 1 small call not shown"
    labels = [box["label"] for box in picture["nodes"]]
    assert "for a of b" in labels
    assert labels[-1].endswith("more calls")
    hidden = int(labels[-1].split()[0])
    assert hidden + len(labels) - 2 == 62
    assert len(labels) <= MOST_BOXES
    assert max(box["pos"]["y"] for box in picture["nodes"]) < MOST_ROWS


def test_a_box_keeps_its_id_when_code_is_added_above_it(draw):
    before = draw({"a.ts": "function f(zero, one, two) { one(); two() }"}, "f")
    after = draw({"a.ts": "// more\nfunction f(zero, one, two) { zero(); one(); two() }"}, "f")
    assert {box["id"] for box in before["nodes"]} < {box["id"] for box in after["nodes"]}


def test_a_call_named_like_a_reserved_box_gets_another_id(draw):
    ids = [box["id"].split("#")[1] for box in draw({"a.ts": "function f(fn) { fn() }"}, "f")["nodes"]]
    assert ids == ["fn", "fn~2"]


def test_every_picture_fits_the_schema(git, write):
    jsonschema = pytest.importorskip("jsonschema")
    odd = """class A { #run = () => { do { switch (a) { case 1: continue; default: throw b } } while (c) } }
    export default () => { for (;;) { try { if (a) return } finally { x?.[0]() } } }
    o: for (const k in q) { for (let i = 0; i < 3; i++) { if (k) continue o; else break o } }
    const C = () => <B on={() => { save() }}>{list.map(i => <D key={i} />)}</B>"""
    write({"charge.ts": CHARGE, "log.ts": LOG, "odd.tsx": odd})
    db = update(git.root, print).db
    pictures = [draw_function(db, node) for (node,) in db.execute("SELECT id FROM nodes ORDER BY id").fetchall()]
    pictures += [draw_loop(db, loop) for (loop,) in db.execute("SELECT id FROM loops ORDER BY id").fetchall()]
    definitions = json.loads(SCHEMA.read_text())["$defs"]
    for picture in pictures:
        parts = {"graph": [picture["graph"]], "node": picture["nodes"], "edge": picture["edges"]}
        parts["loop"] = [picture["loop"]] if "loop" in picture else []
        for part, values in parts.items():
            for value in values:
                jsonschema.validate(value, {"$defs": definitions, "$ref": f"#/$defs/{part}"})
        places = [tuple(box["pos"].values()) for box in picture["nodes"]]
        ids = [box["id"] for box in picture["nodes"]]
        assert len(set(places)) == len(places) and len(set(ids)) == len(ids)
        assert {end for wire in picture["edges"] for end in (wire["from"], wire["to"])} <= set(ids)
