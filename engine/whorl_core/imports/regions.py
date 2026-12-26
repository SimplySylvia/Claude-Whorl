"""Mark the circles and the hubs on the pictures of the folders, for the lens that shows modules."""

from collections import Counter

from ..layout.folders import counted
from .draw import file_name


def mark_folders(places, circles, hubs):
    """
    Say on each picture of a folder which of its boxes take part in the same circle, and which file is a hub.

    Parameters
    ----------
    places : list of dict
        The pictures of the folders and the files. The boxes get a ``module``.
    circles : list of circles.Circle
        The circles.
    hubs : list of hubs.Hub
        The hubs.
    """
    within = {}
    for number, circle in enumerate(circles):
        for file in circle.group:
            for place in _around(file):
                within.setdefault(place, set()).add(number)
    middle = {hub.file for hub in hubs}
    for picture in places:
        if picture["graph"]["kind"] != "folder":
            continue
        boxes = [box for box in picture["nodes"] if "file" in box]
        for box in boxes:
            if box["file"] in middle:
                box["module"] = f"{file_name(box['file'])} · in the middle"
        _mark_circles(boxes, circles, within)


def _mark_circles(boxes, circles, within):
    """
    Give the boxes of each circle the same module.

    Parameters
    ----------
    boxes : list of dict
        The folders and files on one picture. A box is only in one circle: the one that takes in the most boxes here.
    circles : list of circles.Circle
        The circles.
    within : dict of str to set of int
        The numbers of the circles that have a file in each folder, and of those that each file is in.
    """
    here = Counter(number for box in boxes for number in within.get(box["file"], ()))
    marked = set()
    for number in sorted(here, key=lambda one: (-here[one], -len(circles[one].group), one)):
        taken = [box for box in boxes if number in within.get(box["file"], ()) and box["id"] not in marked]
        if len(taken) > 1:
            circle = circles[number]
            for box in taken:
                box["module"] = f"{file_name(circle.way[0].file)} circle · {counted(len(circle.group), 'file')}"
                marked.add(box["id"])


def _around(file):
    """
    List a file and the folders it is in.

    Parameters
    ----------
    file : str
        Its path.

    Yields
    ------
    str
        The path of each, with a ``/`` at the end of a folder's.
    """
    yield file
    for at, letter in enumerate(file):
        if letter == "/":
            yield file[: at + 1]
