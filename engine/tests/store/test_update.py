"""The store, and that an update gives the same map as starting from nothing."""

import random

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.store import update as updating
from whorl_core.store.update import update

APP = {
    "tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}',
    "src/a.ts": "import { b } from '@/b'\nexport function a() { for (const x of y) b(x) }",
    "src/b.ts": "import { c } from './c'\nexport const b = () => c()",
    "src/c.ts": "import { a } from './a'\nexport async function c() { await a() }",
}

EDITS = [
    {"src/b.ts": "export const b = () => {}"},
    {"src/a.ts": "// moved\n\nimport { b } from '@/b'\nexport function a() { for (const x of y) b(x) }"},
    {"src/b.ts": None},
    {"src/b/index.ts": "export function b() {}"},
    {"src/b/index.ts": None, "src/b.ts": APP["src/b.ts"]},
    {"src/c.ts": "export * from './d'", "src/d.ts": "export function c() { c() }"},
    {"tsconfig.json": "{}"},
    {"tsconfig.json": APP["tsconfig.json"], "package.json": '{"name": "x"}'},
    {"src/a.ts": "function ("},
]


def everything(db):
    """
    Read every table.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to list
        The rows of each table.
    """
    tables = [name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    return {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in tables}


def _without_drawings(tables):
    """
    Leave out the pictures that are kept, which a new store has none of.

    Parameters
    ----------
    tables : dict of str to list
        The rows of each table.

    Returns
    -------
    dict of str to list
        The same, with no row for a picture.
    """
    return {**tables, "drawings": []}


@pytest.mark.parametrize("seed", range(2))
def test_an_update_equals_a_map_from_nothing(git, write, tmp_path, seed):
    edits = EDITS * 2
    if seed:
        random.Random(seed).shuffle(edits)
    write(APP)
    update(git.root, print).db.close()
    for step, edit in enumerate(edits):
        write(edit)
        updated, fresh = update(git.root, print).db, update(git.root, print, tmp_path / f"{step}.db").db
        assert _without_drawings(everything(updated)) == everything(fresh)
        # The second draws everything. The first has the pictures it kept from the steps before.
        assert build_graph(updated, git.root) == build_graph(fresh, git.root)
        updated.close()
        fresh.close()


def test_only_what_rests_on_a_change_is_worked_out_again(git, write):
    write({**APP, "src/alone.ts": "export const x = 1"})
    assert update(git.root, print).joined == 4
    assert update(git.root, print).joined == 0
    write({"src/alone.ts": "export const x = 2"})
    assert update(git.root, print).joined == 1
    write({"src/c.ts": APP["src/c.ts"] + "\n"})
    assert update(git.root, print).joined == 2
    write({"tsconfig.json": APP["tsconfig.json"] + "\n"})
    assert update(git.root, print).joined == 0


def test_the_store_says_who_calls_whom(git, write):
    write(APP)
    db = update(git.root, print).db
    name = dict(db.execute("SELECT id, name FROM nodes"))
    edges = db.execute("SELECT from_node, to_node, kind, count FROM edges").fetchall()
    assert sorted((name[a], name[b], kind, count) for a, b, kind, count in edges) == [
        ("a", "b", "call", 1), ("b", "c", "call", 1), ("c", "a", "async_call", 1),
    ]
    assert db.execute("SELECT kind, async FROM loops ORDER BY kind").fetchall() == [("iteration", 0), ("recursion", 1)]


def test_a_loop_keeps_its_id_when_another_is_added_above(git, write):
    write({"a.ts": "function f() { for (const b of bs) {} }"})
    [before] = update(git.root, print).db.execute("SELECT id FROM loops").fetchall()
    write({"a.ts": "function f() { while (x) {}\n for (const b of bs) {} }"})
    assert before in update(git.root, print).db.execute("SELECT id FROM loops WHERE number = 1").fetchall()


def test_a_store_made_by_another_version_is_thrown_away(git, write, monkeypatch):
    write(APP)
    update(git.root, print).db.close()
    monkeypatch.setattr(updating, "MADE_BY", "other")
    assert update(git.root, print).joined == 3


def test_a_damaged_store_is_made_again(git, write):
    write(APP)
    update(git.root, print).db.close()
    (git.root / ".whorl" / "graph.db").write_bytes(b"not a store at all" * 100)
    assert update(git.root, print).joined == 3


def test_the_store_is_not_for_committing(git, write):
    write(APP)
    update(git.root, print).db.close()
    assert "graph.db*" in (git.root / ".whorl" / ".gitignore").read_text().splitlines()
