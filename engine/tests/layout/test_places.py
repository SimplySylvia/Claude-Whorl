"""The way in to a repo: which folders, files and functions get a box, what the wires count, and where boxes stand."""

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.layout.arrange import MOST_COLUMNS, MOST_IN_COLUMN, arrange
from whorl_core.layout.sheets import MOST_BOXES, MOST_WIRES
from whorl_core.store.update import update

CODE = "export function {0}() {{ go() }}\n"


@pytest.fixture
def places(git, write):
    """
    Map some code and draw its folders and files.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives each picture of a folder or a file by its title: its record, its boxes by
        label, and its wires as ``from > to: count``.
    """

    def run(files):
        """
        Draw them.

        Parameters
        ----------
        files : dict of str to str
            What each holds, by path.

        Returns
        -------
        dict of str to tuple of (dict, dict, list of str)
            The pictures.
        """
        write(files)
        db = update(git.root, lambda _: None).db
        graph = build_graph(db, git.root)
        db.close()
        opened = {link for box in graph["nodes"] for link in box.get("opens", ())}
        assert [picture["id"] for picture in graph["graphs"] if picture["id"] not in opened] == [graph["graphs"][0]["id"]]
        found = {}
        for picture in graph["graphs"]:
            if picture["kind"] in ("folder", "file"):
                boxes = {box["id"]: box for box in graph["nodes"] if box["id"].startswith(picture["id"] + "#")}
                wires = [
                    f"{boxes[wire['from']]['label']} > {boxes[wire['to']]['label']}: {wire['count']}"
                    for wire in graph["edges"]
                    if wire["from"] in boxes
                ]
                found[picture["title"]] = picture, {box["label"]: box for box in boxes.values()}, wires
        return found

    return run


def test_the_front_page_has_the_folders_and_files_and_counts_the_calls_between_them(places):
    drawn = places({
        "package.json": '{"name": "shop"}',
        "start.ts": "import { add } from './lib/cart'\nadd()\nadd()\n",
        "lib/cart.ts": "import { log } from './log'\nexport function add() { log(1) }\n",
        "lib/log.ts": "export function log(e) { console.log(e) }\n",
        "lib/types.ts": "export type Cart = {}\n",
    })
    front, boxes, wires = drawn["shop"]
    assert (front["layer"], front["kind"]) == ("L0", "folder")
    assert {label: box["sub"] for label, box in boxes.items()} == {"lib/": "2 files · 2 fns", "start.ts": "1 function"}
    assert wires == ["start.ts > lib/: 2"]
    lib, boxes, wires = drawn["lib/"]
    assert lib["file"] == "lib/"
    assert lib["note"] == "1 file with no functions not drawn"
    assert list(boxes) == ["cart.ts", "log.ts"]
    assert wires == ["cart.ts > log.ts: 1"]


def test_a_file_shows_its_functions_the_code_outside_them_and_the_calls_between_them(places):
    code = "const Row = memo(() => <li />)\nexport function List() {\n  const save = () => { go() }\n  save()\n  return <Row />\n}\n"
    graph, boxes, wires = places({"list.tsx": code, "other.ts": CODE.format("other")})["list.tsx"]
    assert (graph["layer"], graph["kind"], graph["file"], graph["start_line"]) == ("L1", "file", "list.tsx", 1)
    assert {label: box["sub"] for label, box in boxes.items()} == {
        "list.tsx": "the code outside every function",
        "Row()": "L1",
        "List()": "L2–6",
        "save()": "L3 · made in List()",
    }
    assert sorted(wires) == ["List() > Row(): 1", "List() > save(): 1"]


def test_a_folder_with_one_thing_in_it_is_skipped(places):
    drawn = places({
        "src/app/login/page.tsx": CODE.format("Login"),
        "src/app/api/auth.ts": CODE.format("auth"),
        "src/app/api/orders/route.ts": CODE.format("get"),
        "src/app/api/carts/route.ts": CODE.format("get"),
    })
    assert [title for title, (graph, *_) in drawn.items() if graph["kind"] == "folder"] == ["my app", "api/"]
    assert list(drawn["my app"][1]) == ["api/", "login/page.tsx"]
    assert "login/page.tsx" in drawn  # the file's own picture has the name its box has
    assert list(drawn["api/"][1]) == ["auth.ts", "carts/route.ts", "orders/route.ts"]


def test_the_front_page_shows_the_packages_and_not_only_the_folder_around_them(places):
    files = {f"{path}/{name}.ts": CODE.format(name) for path in ("apps/web", "apps/api", "packages/db") for name in "ab"}
    drawn = places(files)
    assert list(drawn["my app"][1]) == ["apps/api/", "apps/web/", "packages/db/"]
    assert "apps/" not in drawn


def test_a_repo_with_one_file_has_a_front_page(places):
    drawn = places({"src/a.ts": CODE.format("a")})
    assert list(drawn["my app"][1]) == ["a.ts"]


def test_what_does_not_fit_is_one_box_further(places):
    calls = "".join(f"import {{ f{n} }} from './f{n:02}'\nf{n}()\n" for n in range(50, 60))
    files = {f"f{n:02}.ts": CODE.format(f"f{n}") for n in range(60)}
    drawn = places({**files, "main.ts": calls})
    front, boxes, wires = drawn["my app"]
    assert len(boxes) == MOST_BOXES
    assert {f"f{n}.ts" for n in range(50, 60)} < set(boxes)
    assert "22 more" in boxes
    rest, others, _ = drawn["my app · 22 more"]
    assert len(others) == 22
    assert rest["id"] in boxes["22 more"]["opens"]


def test_only_the_strongest_wires_are_drawn_and_the_others_are_counted(places):
    names = "abcdefgh"
    files = {}
    for at, name in enumerate(names):
        others = [other for other in names if other != name]
        lines = [f"import {{ {other} }} from './{other}'" for other in others]
        calls = "; ".join(f"{other}()" for other in others for _ in range(names.index(other) + 1))
        files[f"{name}.ts"] = "\n".join([*lines, f"export function {name}() {{ {calls} }}"])
    front, boxes, wires = places(files)["my app"]
    assert len(wires) == MOST_WIRES * len(boxes)
    assert front["note"] == f"{8 * 7 - len(wires)} weaker links not drawn"
    assert "a.ts > h.ts: 8" in wires
    assert any("a.ts" in wire for wire in wires)


def test_calls_run_from_left_to_right_and_only_the_weakest_of_a_circle_runs_back():
    at = arrange(["c", "b", "a"], [("a", "b"), ("b", "c"), ("c", "a")])
    assert [at[key][0] for key in "abc"] == [0, 1, 2]


def test_no_two_boxes_share_a_place_and_a_tall_column_is_split():
    keys = [f"k{n:02}" for n in range(40)]
    at = arrange(keys, [("k00", key) for key in keys[1:25]])
    assert len(set(at.values())) == 40
    assert at["k00"][0] == 0
    joined = [at[key] for key in keys[1:25]]
    assert max(row for _, row in joined) < MOST_IN_COLUMN
    assert min(row for _, row in (at[key] for key in keys[25:])) >= MOST_IN_COLUMN


def test_a_long_way_ends_in_the_last_column():
    keys = [f"k{n}" for n in range(9)]
    at = arrange(keys, list(zip(keys, keys[1:], strict=False)))
    assert max(column for column, _ in at.values()) == MOST_COLUMNS - 1
