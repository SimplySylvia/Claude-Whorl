"""What whorl reads in a file."""

import pytest

from whorl_core.facts import extract


def read(code, language="ts"):
    """
    Read some code.

    Parameters
    ----------
    code : str
        The code.
    language : str, optional
        ``ts`` or ``tsx``.

    Returns
    -------
    dict
        Its facts.
    """
    return extract(code.encode(), language)


def functions(code, language="ts"):
    """
    List the functions in some code.

    Parameters
    ----------
    code : str
        The code.
    language : str, optional
        ``ts`` or ``tsx``.

    Returns
    -------
    list of str
        Their full names, in order, without the file's own.
    """
    return list(read(code, language)["functions"])[1:]


@pytest.mark.parametrize(
    ("code", "names"),
    [
        ("function load() {}", ["load"]),
        ("const load = () => 1", ["load"]),
        ("const load = (() => 1) as Loader", ["load"]),
        ("const save = useCallback(() => {}, [])", ["save"]),
        ("const stop = bus.on('open', () => stop())", ["<on>"]),
        ("const done = await run(() => 1)", ["<run>"]),
        ("items.map(x => x)", ["<map>"]),
        ("export default () => {}", ["default"]),
        ("export default function main() {}", ["main"]),
        ("class Cart { add() {} static empty = () => {}; #sum() {} }", ["Cart.add", "Cart.empty", "Cart.~sum"]),
        ("const Cart = class { add() {} }", ["Cart.add"]),
        ("const api = { load() {}, save: () => {}, 'a/b c': () => {} }", ["api.load", "api.save", "api.a|bc"]),
        ("const api = { v1: { load() {} }, v2: wrap({ load() {} }) }", ["api.v1.load", "api/<load>"]),
        ("send({ onDrop() {}, onEnd: () => {} })", ["<onDrop>", "<onEnd>"]),
        ("export default { load() {} }", ["<load>"]),
        ("function outer() { function inner() {} }", ["outer", "outer/inner"]),
        ("a.map(x => x); a.map(y => y)", ["<map>", "<map>~2"]),
        ("module.exports.run = function () {}", ["module.exports.run"]),
        ("const { a } = () => {}", ["<function>"]),
        ("const make = () => { return () => 1 }", ["make", "make/<return>"]),
        ("const o = { [key + 1]() {} }", ["o.[key+1]"]),
    ],
)
def test_every_function_gets_a_name(code, names):
    assert functions(code) == names


def test_a_function_in_jsx_is_named_for_its_attribute():
    assert functions("const B = () => <button onClick={() => go()} />", "tsx") == ["B", "B/<onClick>"]


@pytest.mark.parametrize(
    ("code", "call"),
    [
        ("stripe.charges.create(1)", {"to": "stripe.charges.create", "how": "call", "await": False}),
        ("await db?.query('x')", {"to": "db.query", "how": "call", "await": True}),
        ("await db.get<Row<number>>(1)", {"to": "db.get", "how": "call", "await": True}),
        ("await (load())!", {"to": "load", "how": "call", "await": True}),
        ("new Queue('orders')", {"to": "Queue", "how": "new", "await": False}),
        ("(client as any).send()", {"to": "client.send", "how": "call", "await": False}),
        ("handlers[name]()", {"to": "?", "how": "call", "await": False}),
        ("make().run", {"to": "make", "how": "call", "await": False}),
    ],
)
def test_a_call_says_what_it_calls_and_how(code, call):
    assert read(code)["functions"]["<file>"]["calls"] == [{**call, "loop": None}]


@pytest.mark.parametrize(
    ("code", "waits"),
    [("await Promise.all([a(), 2])", True), ("Promise.all([a()])", False), ("await keep([a()])", False)],
)
def test_a_call_in_a_list_is_waited_for_when_the_whole_list_is(code, waits):
    assert [call["await"] for call in read(code)["functions"]["<file>"]["calls"] if call["to"] == "a"] == [waits]


def test_a_call_on_the_result_of_another_call_has_no_known_start():
    assert [call["to"] for call in read("make().run()")["functions"]["<file>"]["calls"]] == ["?.run", "make"]


def test_jsx_calls_components_but_not_html():
    calls = read("const P = () => <div><Card.Body /><Row>x</Row></div>", "tsx")["functions"]["P"]["calls"]
    assert [(call["to"], call["how"]) for call in calls] == [("Card.Body", "jsx"), ("Row", "jsx")]


def test_loops_know_their_kind_and_the_loop_around_them():
    code = """
    async function f() {
      for (const a of as) { while (x) { one() } }
      for (const k in o) {}
      for await (const e of es) {}
      for (let i = 0; i < 9; i++) { two(); items.map(() => three()) }
      do {} while (y)
    }
    """
    found = read(code)["functions"]
    assert [(loop["kind"], loop["in"], loop["await"]) for loop in found["f"]["loops"]] == [
        ("for-of", None, False), ("while", 0, False), ("for-in", None, False), ("for-of", None, True), ("for", None, False),
        ("do", None, False),
    ]
    assert {call["to"]: call["loop"] for call in found["f"]["calls"]} == {"one": 1, "two": 4, "items.map": 4}
    assert found["f/<map>"]["calls"][0]["loop"] is None


def test_names_are_the_ones_a_function_makes_itself():
    code = "function f(a, { b, c: d = 1 }, ...rest) { const [e] = a; let g; for (const h of a) {} class K {} function n() {} send({ o() {} }) }"
    assert read(code)["functions"]["f"]["names"] == ["K", "a", "b", "d", "e", "g", "h", "n", "rest"]


def test_imports():
    code = """
    import def, { a, b as c, type T } from './x'
    import * as all from "y"
    import 'effect'
    import type { U } from 'types'
    import { type V } from 'types'
    import old = require('old')
    const later = () => import('./later')
    """
    assert read(code)["imports"] == [
        {"from": "./x", "names": {"def": "default", "a": "a", "c": "b"}},
        {"from": "y", "names": {"all": "*"}},
        {"from": "effect", "names": {}},
        {"from": "old", "names": {"old": "*"}},
        {"from": "./later", "names": {}, "later": True},
    ]


def test_exports():
    code = """
    export const a = 1, { b } = o
    export function f() {}
    export class K {}
    export enum E { X }
    export interface I {}
    export type T = string
    const local = 1
    export { local as shared, type T2 }
    export default local
    export * from './all'
    export * as ns from './ns'
    export { x, y as z } from './some'
    export type { Q } from './types'
    """
    found = read(code)
    assert found["exports"] == {"a": "a", "b": "b", "f": "f", "K": "K", "E": "E", "shared": "local", "default": "local"}
    assert found["passed_on"] == [
        {"from": "./all", "name": "*", "as": "*"},
        {"from": "./ns", "name": "*", "as": "ns"},
        {"from": "./some", "name": "x", "as": "x"},
        {"from": "./some", "name": "y", "as": "z"},
    ]


def test_moving_code_down_the_page_changes_only_the_lines():
    code = "function f() {\n  for (;;) { g() }\n}\n"
    before, after = read(code), read("// a note\n\n" + code)
    assert (before.pop("lines")["f"], after.pop("lines")["f"]) == (
        {"at": [1, 3], "calls": [2], "loops": [[2, 2]], "blocks": [[[2, 2], [2, 2]]], "dead": [[]]},
        {"at": [3, 5], "calls": [4], "loops": [[4, 4]], "blocks": [[[4, 4], [4, 4]]], "dead": [[]]},
    )
    assert before == after


def test_a_hash_changes_with_the_code_and_not_with_its_layout():
    first, spaced, changed = (
        read(code)["functions"]["f"]["hash"]
        for code in ("function f() { g(1) }", "function f() {\n  // why\n  g( 1 )\n}", "function f() { g(2) }")
    )
    assert first == spaced != changed


def test_windows_line_ends_give_the_same_facts():
    code = "function f() {\n  return `a\n  b`\n}\n"
    assert read(code) == read(code.replace("\n", "\r\n"))


def test_code_that_is_half_written_still_gives_what_can_be_read():
    found = read("function good() {}\nfunction bad( {\n")
    assert found["broken"] and "good" in found["functions"]


def test_a_class_says_what_it_extends_and_what_its_fields_are():
    code = """
    class A extends ns.Base<X> {
      constructor(private readonly orders: Orders, plain: Plain) { super() }
      made = new Queue<Job>()
      many: Orders[]
    }
    class B extends mixin(C) {}
    """
    assert read(code)["classes"] == {
        "A": {"extends": "ns.Base", "fields": {"orders": "Orders", "made": "Queue"}},
        "B": {"extends": None, "fields": {}},
    }
