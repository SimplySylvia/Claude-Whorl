"""Where a call leads."""

import pytest

from whorl_core.facts import extract
from whorl_core.join.calls import Calls
from whorl_core.join.modules import Modules
from whorl_core.join.settings import Settings


def leads(files, function="<file>"):
    """
    Follow the calls of one function in ``a.ts``.

    Parameters
    ----------
    files : dict of str to str
        What each file holds.
    function : str, optional
        The function.

    Returns
    -------
    list of str
        For each call its kind, the file and the name.
    """
    facts = {path: extract(code.encode(), "ts") for path, code in files.items() if path.endswith(".ts")}
    settings = Settings({path: text for path, text in files.items() if path.endswith(".json")})
    found, _, _ = Calls(facts, Modules(facts.keys(), settings)).follow("a.ts")
    return [" ".join(filter(None, lead[:3])) for lead in found[function]]


@pytest.mark.parametrize(
    ("code", "lead"),
    [
        ("function f() {} f()", "function a.ts f"),
        ("const f = () => {}; f()", "function a.ts f"),
        ("const api = { v1: { f() {} } }; api.v1.f()", "function a.ts api.v1.f"),
        ("class A { static make() {} } A.make()", "function a.ts A.make"),
        ("class A { constructor() {} } new A()", "function a.ts A.constructor"),
        ("class A {} new A()", "value a.ts A"),
        ("const db = connect; db.query()", "value a.ts db"),
        ("fetch('x')", "builtin fetch"),
        ("import Stripe from 'stripe'; new Stripe()", "package stripe"),
        ("import { f } from './gone'; f()", "unresolved imported file not read"),
        ("rows[0]()", "unresolved called on a result"),
        ("send({ f() {} }); f()", "builtin f"),
    ],
)
def test_a_call_in_one_file(code, lead):
    assert leads({"a.ts": code})[-1] == lead


@pytest.mark.parametrize(
    ("code", "function", "lead"),
    [
        ("function f() {} function g() { function f() {} f() }", "g", "function a.ts g/f"),
        ("function f() {} function g(f) { f() }", "g", "unresolved a value made while running"),
        ("function g(f) { send({ f: () => f() }) }", "g/<f>", "unresolved a value made while running"),
        ("function g() { const o = { f() {} }; o.f() }", "g", "function a.ts g/o.f"),
        ("const g = function again() { again() }", "again", "function a.ts again"),
        ("function g() { if (a) { const f = () => 1 } else { const f = () => 2; f() } }", "g", "unresolved two functions with this name"),
        ("class A { f() {} g() { [1].map(() => this.f()) } }", "A.g/<map>", "function a.ts A.f"),
        ("class A { f() {} g() { [1].map(function () { this.f() }) } }", "A.g/<map>", "unresolved this outside a class"),
        ("class B { f() {} } class A extends B { g() { this.f() } }", "A.g", "function a.ts B.f"),
        ("class B { f() {} } class A extends B { f() { super.f() } }", "A.f", "function a.ts B.f"),
        ("class B { f() {} } class A { constructor(private b: B) {} g() { this.b.f() } }", "A.g", "function a.ts B.f"),
        ("interface B {} class A { b: B; g() { this.b.f() } }", "A.g", "unresolved type not followed"),
        ("class A { constructor() {} static g() { return new this() } }", "A.g", "function a.ts A.constructor"),
        ("class A { static g() { return new this() } }", "A.g", "unresolved method not found"),
        ("class A extends A { g() { this.f() } }", "A.g", "unresolved method not found"),
    ],
)
def test_a_call_inside_a_function(code, function, lead):
    assert leads({"a.ts": code}, function)[-1] == lead


@pytest.mark.parametrize(
    ("code", "others", "lead"),
    [
        ("import { f } from './b'; f()", {"b.ts": "export function f() {}"}, "function b.ts f"),
        ("import { f } from './b.js'; f()", {"b.ts": "export function f() {}"}, "function b.ts f"),
        ("import { g } from './b'; g()", {"b.ts": "function f() {} export { f as g }"}, "function b.ts f"),
        ("import f from './b'; f()", {"b/index.ts": "export default () => {}"}, "function b/index.ts default"),
        ("import * as b from './b'; b.f()", {"b.ts": "export function f() {}"}, "function b.ts f"),
        ("import { api } from './b'; api.f()", {"b.ts": "export const api = { f() {} }"}, "function b.ts api.f"),
        ("import { f } from './b'; f()", {"b.ts": "export * from './c'", "c.ts": "export function f() {}"}, "function c.ts f"),
        ("import { f } from './b'; f()", {"b.ts": "import { f } from './c'; export { f }", "c.ts": "export function f() {}"}, "function c.ts f"),
        ("import { f } from './b'; f()", {"b.ts": "export * from 'x'"}, "package x"),
        ("import { f } from './b'; f()", {"b.ts": "export * from 'x'; export * from 'y'"}, "unresolved export not found"),
        ("import { f } from './b'; f()", {"b.ts": "export { f } from './a'"}, "unresolved export not found"),
        ("import { f } from './b'; f()", {"b.ts": "export * from './b'"}, "unresolved export not found"),
    ],
)
def test_a_call_to_another_file(code, others, lead):
    assert leads({"a.ts": code, **others})[-1] == lead
