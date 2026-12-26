"""Which files are in the middle of many others, and how the files around them are put together."""

from whorl_core.export.graph import build_graph
from whorl_core.imports.around import MOST_BOXES, draw_hub
from whorl_core.imports.hubs import FEWEST, Hub, hubs
from whorl_core.store.update import update


def around(count, before=FEWEST):
    """
    Write a file in the middle of others.

    Parameters
    ----------
    count : int
        How many files it needs.
    before : int, optional
        How many need it.

    Returns
    -------
    dict of str to str
        What each file holds, by path.
    """
    lines = "".join(f"import {{ part as p{n} }} from './parts/p{n}'\n" for n in range(count))
    middle = f"{lines}export const all = () => [{', '.join(f'p{n}' for n in range(count))}]"
    parts = {f"src/parts/p{n}.ts": "export const part = 1" for n in range(count)}
    users = {f"src/pages/u{n}.ts": "import { all } from '../all'\nexport const page = () => all()" for n in range(before)}
    return {"src/all.ts": middle, **parts, **users}


def test_both_sides_have_to_be_full(git, write):
    write(around(FEWEST))
    db = update(git.root, print).db
    [hub] = hubs(db)
    db.close()
    assert (hub.file, len(hub.before), len(hub.after), hub.after["src/parts/p3.ts"]) == ("src/all.ts", FEWEST, FEWEST, 4)
    write(around(FEWEST, FEWEST - 1))
    (git.root / f"src/pages/u{FEWEST - 1}.ts").unlink()
    db = update(git.root, print).db
    assert hubs(db) == []
    db.close()


def test_a_large_repo_asks_for_more_than_most_files_have(tmp_path):
    import sqlite3

    db = sqlite3.connect(tmp_path / "a.db")
    db.execute("CREATE TABLE needs (file, number, to_file, use, line)")
    rows = [(f"{a}.ts", b, f"{b}.ts", "later", 1) for a in range(20) for b in range(20) if a != b]
    db.executemany("INSERT INTO needs VALUES (?, ?, ?, ?, ?)", rows)
    assert hubs(db) == []


def test_files_are_put_together_by_folder_until_they_fit():
    before = {f"web/{folder}/{name}.ts": 1 for folder in "abc" for name in "xyz"} | {"web/main.ts": 1, "cli/run.ts": 1}
    after = {f"lib/{name}/index.ts": 1 for name in "abcdefgh"}
    picture = draw_hub(Hub("core/all.ts", before, after))
    middle, *others = [(box["label"], box["kind"], box["pos"]["x"]) for box in picture["nodes"]]
    assert middle == ("all.ts", "file", 1)
    assert others == [
        *((f"{name}/ · 3 files", "folder", 0) for name in "abc"),
        ("run.ts", "file", 0), ("main.ts", "file", 0), ("lib/ · 8 files", "folder", 2),
    ]
    assert [wire["count"] for wire in picture["edges"]] == [3, 3, 3, 1, 1, 8]
    assert len(others) <= 2 * MOST_BOXES


def test_a_box_leads_to_the_hub_and_on_to_the_file(git, write):
    write(around(FEWEST))
    db = update(git.root, print).db
    graph = build_graph(db, git.root)
    db.close()
    [way_in] = [box for box in graph["nodes"] if box["label"] == "Files in the middle"]
    [listed] = [box for box in graph["nodes"] if box["id"].startswith(f"{way_in['opens'][0]}#")]
    middle = next(box for box in graph["nodes"] if box["id"] == f"{listed['opens'][0]}#0")
    assert (middle["label"], middle["opens"][0][:5]) == ("all.ts", "file-")
