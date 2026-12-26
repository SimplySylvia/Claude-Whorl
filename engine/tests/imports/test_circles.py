"""Which files need each other, and which way round is shown."""

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.imports.circles import circles
from whorl_core.store.update import update


@pytest.fixture
def ways(git, write):
    """
    Find the circles in some files.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by name without its ending. Gives the files on each way round, the use of each import, and how
        many files can reach each other.
    """

    def run(files):
        """
        Write the files and find the circles.

        Parameters
        ----------
        files : dict of str to str
            What each holds.

        Returns
        -------
        list of tuple of (str, str, int)
            One for each circle.
        """
        write({f"{name}.ts": code for name, code in files.items()})
        db = update(git.root, print).db
        found = [(" ".join(step.file[:-3] for step in one.way), " ".join(step.use for step in one.way), one.files) for one in circles(db)]
        db.close()
        return found

    return run


def needs(*others, use="export const f = () => [{}]"):
    """
    Write a file that imports others.

    Parameters
    ----------
    *others : str
        Their names.
    use : str, optional
        The code that uses them.

    Returns
    -------
    str
        The code.
    """
    return "".join(f"import {{ {name} }} from './{name}'\n" for name in others) + use.format(", ".join(others))


@pytest.mark.parametrize(
    ("use", "way"),
    [
        ("export const f = () => b", [("a b", "later later", 2)]),
        ("export const f = b()", [("a b", "load later", 2)]),
        ("export const f = { b }", [("a b", "later later", 2)]),
        ("export class C extends b {}", [("a b", "load later", 2)]),
        ("export class C { f = b }", [("a b", "later later", 2)]),
        ("export class C { static f = b.c }", [("a b", "load later", 2)]),
        ("export { b }", [("a b", "later later", 2)]),
        ("@Injectable() export class C { constructor(private x: b) {} }", [("a b", "load later", 2)]),
        ("export class C { constructor(private x: b) {} }", []),
        ("export type T = b", []),
        ("export type T = typeof b.c", []),
        ("", []),
    ],
)
def test_what_an_import_is_for(ways, use, way):
    assert ways({"a": f"import {{ b }} from './b'\n{use}", "b": "import { a } from './a'\nexport function b() { return a }"}) == way


def test_an_arrow_function_is_not_there_before_its_line_has_run(ways):
    files = {"a": needs("b", use="export const menu = {{ {} }}"), "b": "import { menu } from './a'\nexport const b = () => menu"}
    assert ways(files) == [("a b", "load later", 2)]
    files["b"] = files["b"].replace("const b = () => menu", "function b() { return menu }")
    assert ways(files) == [("a b", "later later", 2)]


def test_the_way_that_can_break_goes_before_a_shorter_one(ways):
    files = {"a": needs("b"), "b": needs("a", "c"), "c": needs("d", use="export const x = {}"), "d": needs("b")}
    assert ways(files) == [("b c d", "later load later", 4)]


def test_the_shortest_way_of_a_large_group(ways):
    files = {"a": needs("b"), "b": needs("c"), "c": needs("a", "d"), "d": needs("c")}
    assert ways(files) == [("c d", "later later", 4)]


def test_a_change_makes_and_breaks_a_circle(ways):
    assert ways({"a": needs("b"), "b": "export const b = 1"}) == []
    assert ways({"b": needs("a")}) == [("a b", "later later", 2)]
    assert ways({"a": "export const a = 1"}) == []


def test_a_box_leads_to_the_circles_and_on_to_the_files(git, write):
    write({"src/a.ts": needs("b"), "src/b.ts": "export * from './index'", "src/index.ts": "export * from './a'", "src/c.ts": "f(() => 1)"})
    db = update(git.root, print).db
    graph = build_graph(db, git.root)
    db.close()
    boxes = {box["label"]: box for box in graph["nodes"] if "import-circles" in (box["id"].partition("#")[0], *box.get("opens", ()))}
    assert boxes["Import circles"]["opens"] == ["import-circles"]
    [circle] = boxes["a.ts"]["opens"]
    way = [box for box in graph["nodes"] if box["id"].startswith(f"{circle}#")]
    assert [(box["label"], bool(box.get("opens")), box["pos"]) for box in way] == [
        ("a.ts", True, {"x": 0, "y": 0}), ("b.ts", False, {"x": 1, "y": 0}), ("index.ts", False, {"x": 0, "y": 1}),
    ]
    assert {"src/b.ts", "src/index.ts"} <= graph["sources"].keys()


@pytest.mark.parametrize(
    ("files", "found"),
    [
        ({"a.py": "from b import x\ny = 1", "b.py": "from a import y\nx = 1"}, [("a.py b.py", "load load")]),
        ({"a.py": "import b\ny = 1", "b.py": "from a import y\nx = 1"}, [("a.py b.py", "later load")]),
        ({"a.py": "from b import x\ny = 1", "b.py": "def f():\n  from a import y"}, []),
        ({"a.py": "from b import x\ny = 1", "b.py": "if TYPE_CHECKING:\n  from a import y"}, []),
        ({"p/__init__.py": "app = 1\nfrom . import views", "p/views.py": "from . import app"}, []),
        (
            {"a.py": "from p import v\ny = 1", "p/__init__.py": "from .v import v", "p/v.py": "from a import y\nv = 1"},
            [("a.py p/__init__.py p/v.py", "load first load")],
        ),
    ],
)
def test_circles_of_python_files(git, write, files, found):
    write(files)
    db = update(git.root, print).db
    assert [(" ".join(step.file for step in one.way), " ".join(step.use for step in one.way)) for one in circles(db)] == found
    db.close()
