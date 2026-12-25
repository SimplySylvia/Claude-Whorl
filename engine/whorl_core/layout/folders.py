"""Draw the folders of a repo, from the front page down."""

from collections import Counter

from ..store.ids import place_id
from .sheets import MOST_BOXES, Thing, draw_sheets


def draw_folders(app, files, quiet, links, ways_in=()):
    """
    Draw the front page, and every folder that a box on it leads to.

    Parameters
    ----------
    app : str
        The app's name, which is the title of the front page.
    files : dict of str to int
        How many functions each file has to show, by path.
    quiet : list of str
        The files with none, which are counted and not drawn.
    links : dict of tuple of (str, str) to int
        How many calls lead from one file to another.
    ways_in : iterable of sheets.Thing, optional
        The other boxes on the front page, which come first.

    Returns
    -------
    list of dict
        The pictures, by path, with the front page first. There are none when no file has anything to show.
    """
    if not files:
        return []
    inside = inside_of(files)
    front, shown = shown_from(inside)
    ways = _ways(front, shown)
    between, left_out = {folder: Counter() for folder in shown}, Counter()
    for (start, end), count in links.items():
        folder, one, other = _parting(ways[start], ways[end])
        between[folder][one, other] += count
    for path in quiet:
        left_out[_nearest(path, front, shown)] += 1
    pictures = []
    for folder in sorted(shown):
        title = app if folder == front else folder.removeprefix(ways[folder][-1][0])
        # The front page keeps its id when a second folder appears beside the only one.
        graph = {"id": _picture_id("" if folder == front else folder), "title": title, "layer": "L0", "kind": "folder"}
        if folder:
            graph["file"] = folder
        things = [_thing(folder, path, files) for path in shown[folder]]
        notes = [f"{counted(left_out[folder], 'file')} with no functions not drawn"] if left_out[folder] else []
        pictures += draw_sheets(graph, things, between[folder], notes)
        if folder == front:
            _put_first(pictures[0], ways_in)
    return pictures


def _put_first(picture, things):
    """
    Put boxes above all others on a picture.

    Parameters
    ----------
    picture : dict
        The picture, which is changed.
    things : iterable of sheets.Thing
        The boxes.
    """
    boxes = [
        {"id": f"{picture['graph']['id']}#{thing.box['opens'][0]}", **thing.box, "pos": {"x": column, "y": 0}}
        for column, thing in enumerate(things)
    ]
    for box in picture["nodes"] if boxes else ():
        box["pos"]["y"] += 1
    picture["nodes"] = [*boxes, *picture["nodes"]]


def _picture_id(path):
    """
    Name the picture of a file or a folder.

    Parameters
    ----------
    path : str
        Its path. A folder's ends in a ``/``, or is empty for the front page.

    Returns
    -------
    str
        The picture's id.
    """
    return f"{'dir' if is_folder(path) else 'file'}-{place_id(path)}"


def is_folder(path):
    """
    Tell a folder from a file.

    Parameters
    ----------
    path : str
        A path.

    Returns
    -------
    bool
        Whether it is a folder.
    """
    return not path or path.endswith("/")


def _around(path):
    """
    Name the folder that something is in.

    Parameters
    ----------
    path : str
        The path of a file or a folder.

    Returns
    -------
    str
        The folder, with a ``/`` at the end. It is empty for the top of the repo.
    """
    folder = path.rstrip("/").rpartition("/")[0]
    return folder and folder + "/"


def inside_of(files):
    """
    List what each folder holds.

    Parameters
    ----------
    files : iterable of str
        The files.

    Returns
    -------
    dict of str to list of str
        The files and folders in each folder, by its path.
    """
    inside = {"": []}
    for path in sorted(files):
        while path:
            around = _around(path)
            known = around in inside
            inside.setdefault(around, []).append(path)
            if known:
                break
            path = around
    return inside


def shown_from(inside):
    """
    Choose which folders get a picture, and what is on each.

    Parameters
    ----------
    inside : dict of str to list of str
        What each folder holds.

    Returns
    -------
    front : str
        The folder the front page shows.
    shown : dict of str to list of str
        The folders and files on each picture, folders first.

    Notes
    -----
    A folder that holds one thing is only a step on the way to it, so the box leads straight there. On the front page, folders
    that hold nothing but folders, such as ``packages/``, make room for what is in them.
    """
    front = ""
    while len(inside[front]) == 1 and is_folder(inside[front][0]):
        [front] = inside[front]
    first = [_way_down(path, inside) for path in inside[front]]
    opened = []
    for path in first:
        only_folders = is_folder(path) and all(map(is_folder, inside[path]))
        opened += [_way_down(part, inside) for part in inside[path]] if only_folders else [path]
    shown, waiting = {}, [(front, opened if len(opened) <= MOST_BOXES else first)]
    while waiting:
        folder, paths = waiting.pop()
        shown[folder] = sorted(paths, key=lambda path: (not is_folder(path), path))
        for path in filter(is_folder, paths):
            waiting.append((path, [_way_down(part, inside) for part in inside[path]]))
    return front, shown


def _way_down(path, inside):
    """
    Follow folders that hold only one thing.

    Parameters
    ----------
    path : str
        A file or a folder.
    inside : dict of str to list of str
        What each folder holds.

    Returns
    -------
    str
        The first folder on the way down that holds more, or the only file.
    """
    while is_folder(path) and len(inside[path]) == 1:
        [path] = inside[path]
    return path


def _ways(front, shown):
    """
    Work out how to get from the front page to every folder and file.

    Parameters
    ----------
    front : str
        The folder the front page shows.
    shown : dict of str to list of str
        What is on each picture.

    Returns
    -------
    dict of str to list of tuple of (str, str)
        The boxes to open, in order, each as its picture's folder and what it stands for.
    """
    ways, waiting = {front: []}, [front]
    while waiting:
        folder = waiting.pop()
        for path in shown[folder]:
            ways[path] = [*ways[folder], (folder, path)]
            if is_folder(path):
                waiting.append(path)
    return ways


def _parting(one, other):
    """
    Find the picture on which the ways to two files part.

    Parameters
    ----------
    one, other : list of tuple of (str, str)
        The two ways.

    Returns
    -------
    tuple of (str, str, str)
        The picture's folder, and the box to take there for each file.
    """
    return next((here[0], here[1], there[1]) for here, there in zip(one, other, strict=False) if here != there)


def _nearest(path, front, shown):
    """
    Find the picture to count a file with nothing to show on.

    Parameters
    ----------
    path : str
        The file.
    front : str
        The folder the front page shows.
    shown : dict of str to list of str
        What is on each picture.

    Returns
    -------
    str
        The nearest folder around the file that has a picture.
    """
    while path := _around(path):
        if path in shown:
            return path
    return front


def _thing(around, path, files):
    """
    Make the box of a folder or a file.

    Parameters
    ----------
    around : str
        The folder whose picture it is on.
    path : str
        Its path.
    files : dict of str to int
        How many functions each file has to show.

    Returns
    -------
    Thing
        The box. Folders come first when there isn't room for all.
    """
    if is_folder(path):
        found = [count for file, count in files.items() if file.startswith(path)]
        rank, kind, sub = 0, "folder", f"{counted(len(found), 'file')} · {counted(sum(found), 'fn')}"
    else:
        rank, kind, sub = 1, "file", counted(files[path], "function")
    opens = [_picture_id(path)]
    return Thing(path, rank, {"kind": kind, "label": path.removeprefix(around), "sub": sub, "file": path, "opens": opens})


def counted(number, word):
    """
    Write how many there are of something.

    Parameters
    ----------
    number : int
        How many.
    word : str
        What they are, for one of them.

    Returns
    -------
    str
        For example ``1 file`` or ``12 files``.
    """
    return f"{number:,} {word}{'' if number == 1 else 's'}"
