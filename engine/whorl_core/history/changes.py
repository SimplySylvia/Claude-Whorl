"""Say how to turn one map into another, in as few words as it can."""

from difflib import SequenceMatcher

from ..page.parts import hashes, pictures_of, rest_of

LONGEST = 4000
"""How many lines are compared one by one. Where more differ, they are all given again."""


class Taken:
    """
    A map taken apart, to compare it with another one.

    Parameters
    ----------
    graph : dict
        What graph.json would hold.
    findings : dict
        What findings.json would hold.

    Attributes
    ----------
    rest : dict
        What isn't part of any picture or file.
    pictures : dict of str to dict
        The pictures, by id.
    named : dict of str to str
        A hash of each picture.
    files : dict of str to list of str
        The lines of each file.
    findings : dict of str to dict
        The findings, by id.
    rules : dict of str to dict
        What is known about the rules.
    """

    def __init__(self, graph, findings):
        self.rest, self.pictures = rest_of(graph), pictures_of(graph)
        self.named = hashes(self.pictures)
        self.files = {file: source["lines"] for file, source in graph["sources"].items()}
        self.findings = {finding["id"]: finding for finding in findings["findings"]}
        self.rules = findings["rules"]


EMPTY = Taken({"graphs": [], "nodes": [], "edges": [], "loops": [], "sources": {}}, {"findings": [], "rules": {}})
"""A map with nothing on it."""


def change(before, after):
    """
    Say how to turn one map into another.

    Parameters
    ----------
    before, after : Taken
        The two maps.

    Returns
    -------
    dict
        ``rest``, all of it. ``pictures`` and ``findings``, those that are new or differ. ``order``, ``files`` and ``found``, how to
        turn the list of all pictures, files and findings into the other one. ``lines``, the same for the lines of each file that
        differs. Each is a list of ``[at, count, items]``, as `edits` gives it.
    """
    files = {file: before.files.get(file, []) for file in after.files}
    return {
        "rest": after.rest,
        "pictures": [picture for id, picture in after.pictures.items() if before.named.get(id) != after.named[id]],
        "order": id_edits(list(before.pictures), list(after.pictures)),
        "lines": {file: edits(was, after.files[file]) for file, was in files.items() if was != after.files[file]},
        "files": id_edits(list(before.files), list(after.files)),
        "findings": [finding for id, finding in after.findings.items() if before.findings.get(id) != finding],
        "found": id_edits(list(before.findings), list(after.findings)),
    }


def edits(before, after):
    """
    Say how to turn the lines of a file into others.

    Parameters
    ----------
    before, after : list of str
        The lists.

    Returns
    -------
    list of list
        ``[at, count, items]``: from place ``at`` of the first list, take ``count`` away and put ``items`` there. The last place goes
        first, so that no edit moves the place of the next.
    """
    start, end = 0, 0
    while start < min(len(before), len(after)) and before[start] == after[start]:
        start += 1
    while end < min(len(before), len(after)) - start and before[-1 - end] == after[-1 - end]:
        end += 1
    old, new = before[start : len(before) - end], after[start : len(after) - end]
    if not old and not new:
        return []
    if not old or not new or max(len(old), len(new)) > LONGEST:
        return [[start, len(old), new]]
    found = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    return [[start + a, b - a, new[c:d]] for what, a, b, c, d in reversed(found) if what != "equal"]


def id_edits(before, after):
    """
    Say how to turn a list of ids into another. It may be very long, and no id is in it twice.

    Parameters
    ----------
    before, after : list of str
        The lists.

    Returns
    -------
    list of list
        As `edits` gives them. All of it at once when the ids they share stand in another order.
    """
    shared = set(before) & set(after)
    if [id for id in before if id in shared] != [id for id in after if id in shared]:
        return [[0, len(before), after]]
    found, old, new = [], 0, 0
    while old < len(before) or new < len(after):
        at, items = old, []
        while old < len(before) and before[old] not in shared:
            old += 1
        while new < len(after) and after[new] not in shared:
            items.append(after[new])
            new += 1
        if old > at or items:
            found.append([at, old - at, items])
        old, new = old + 1, new + 1
    return found[::-1]
