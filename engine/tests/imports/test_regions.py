"""Which boxes on the pictures of the folders are marked as one circle, or as a file in the middle."""

from whorl_core.imports.circles import Circle, Step
from whorl_core.imports.hubs import Hub
from whorl_core.imports.regions import mark_folders


def circle(*files):
    """
    Make a circle that goes through some files in turn.

    Parameters
    ----------
    *files : str
        The files.

    Returns
    -------
    Circle
        The circle.
    """
    turns = zip(files, [*files[1:], files[0]], strict=True)
    return Circle(tuple(Step(file, to, "later", 1) for file, to in turns), tuple(sorted(files)))


def marked(boxes, circles, hubs=(), kind="folder"):
    """
    Mark one picture.

    Parameters
    ----------
    boxes : list of str
        The path of each of its boxes. Empty for one that stands for no file.
    circles : list of Circle
        The circles.
    hubs : list of str, optional
        The files in the middle.
    kind : str, optional
        What the picture is of.

    Returns
    -------
    list of str or None
        The module of each box.
    """
    nodes = [{"id": f"p#{at}", **({"file": path} if path else {})} for at, path in enumerate(boxes)]
    mark_folders([{"graph": {"kind": kind}, "nodes": nodes}], circles, [Hub(file, {}, {}) for file in hubs])
    return [box.get("module") for box in nodes]


ROUND = "a.ts circle · 3 files"


def test_folders_and_files_of_a_circle_get_the_same_module():
    found = [circle("src/x/a.ts", "src/y/deep/b.ts", "src/c.ts")]
    assert marked(["src/x/", "src/y/", "src/c.ts", "src/z/", ""], found) == [ROUND, ROUND, ROUND, None, None]
    assert marked(["src/y/deep/", "src/y/e.ts"], found) == [None, None]
    assert marked(["src/x/", "src/y/"], found, kind="file") == [None, None]


def test_a_folder_isnt_taken_for_one_whose_name_starts_the_same():
    assert marked(["src/x/", "src/xy/", "src/c.ts"], [circle("src/xy/a.ts", "src/c.ts")])[0] is None


def test_a_box_goes_to_the_circle_with_the_most_boxes_here():
    found = [circle("p/1.ts", "q/1.ts"), circle("p/a.ts", "r/b.ts", "s/c.ts")]
    assert marked(["p/", "q/", "r/", "s/"], found) == [ROUND, None, ROUND, ROUND]


def test_a_file_in_the_middle_is_marked_unless_it_is_in_a_circle():
    assert marked(["a.ts", "b.ts", "x/"], [], hubs=["a.ts", "x/c.ts"]) == ["a.ts · in the middle", None, None]
    assert marked(["a.ts", "b.ts"], [circle("a.ts", "b.ts")], hubs=["a.ts"]) == ["a.ts circle · 2 files"] * 2
