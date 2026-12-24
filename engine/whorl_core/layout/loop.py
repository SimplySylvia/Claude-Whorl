"""Draw a loop: its blocks from top to bottom in code order, the way back, and every way out."""

import json

from .contents import drawn_in, module_of, root_box
from .words import Ids, call_tags, cut, function_label, lines_label, loop_label

HEAD = 0
"""The number of a loop's first block, which decides whether to go round."""

SAID = {"next": None, "back": "next turn", "error": "throws", "return": None, "throw": None, "break": "break"}
"""How a way from one block to another is written on its wire. One that isn't here is written as it is."""

LEFT = {"out": "after the loop", "return": "return", "throw": "throw"}
"""What a box says that stands for leaving the loop."""

MAIN = 1
"""The column a loop runs down. The way in is to the left of it."""


def draw_loop(db, loop):
    """
    Draw a loop.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        The loop's id.

    Returns
    -------
    dict
        ``graph``, ``nodes``, ``edges`` and ``loop``, as graph.json holds them.
    """
    row = db.execute(
        "SELECT l.kind, l.node, l.number, l.written, l.async, l.first_line, l.blocks, l.circle, n.file"
        " FROM loops l JOIN nodes n ON n.id = l.node WHERE l.id = ?", (loop,)
    ).fetchone()
    kind, node, number, written, waits, line, blocks, circle, file = row
    picture = f"lp-{loop}"
    if kind == "recursion":
        nodes, edges, title = _circle(db, picture, json.loads(circle))
        line, home = nodes[0]["lines"][0], node
    else:
        blocks = json.loads(blocks)
        title, home = loop_label(written, blocks[HEAD]["text"]), drawn_in(db, node)
        inner = dict(db.execute("SELECT number, id FROM loops WHERE node = ? AND number IS NOT NULL", (node,)))
        kinds = dict(db.execute("SELECT number, written FROM loops WHERE node = ? AND number IS NOT NULL", (node,)))
        calls = db.execute("SELECT line, name, leads, await, to_node FROM calls WHERE caller = ? AND loop = ? ORDER BY number",
                           (node, number)).fetchall()
        nodes, edges = _Body(picture, blocks, inner, kinds, calls).draw(title)
    for box in nodes:
        box.setdefault("module", module_of(file))
    graph = {"id": picture, "title": f"{title} · {file.rpartition('/')[2]}:{line}", "layer": "L3", "kind": "loop"}
    graph.update(file=file, start_line=line, code_of=f"fn-{home}")
    record = {"id": picture, "kind": kind, "async": "async" if waits else "sync", "implemented_by": f"fn-{home}"}
    head = nodes[0]["id"] if kind == "recursion" else nodes[1]["id"]
    record["witnesses"] = {"L3": _round(head, [box["id"] for box in nodes], edges)}
    record["exits"] = [box["id"] for box in nodes[1:] if "exit" in box.get("tags", ())]
    return {"graph": graph, "nodes": nodes, "edges": edges, "loop": record}


def _round(head, ids, edges):
    """
    List the boxes that a turn of a loop can go through.

    Parameters
    ----------
    head : str
        The box each turn starts at.
    ids : list of str
        Every box, in order.
    edges : list of dict
        The wires.

    Returns
    -------
    list of str
        The boxes that lead back to the head, and the head. It is there on its own when nothing leads back.
    """
    found, waiting = {head}, [head]
    while waiting:
        to = waiting.pop()
        for edge in edges:
            if edge["to"] == to and edge["from"] not in found and edge["from"] != ids[0]:
                found.add(edge["from"])
                waiting.append(edge["from"])
    return [box for box in ids if box in found]


def _circle(db, picture, circle):
    """
    Draw functions that lead back to the first of them.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    picture : str
        The picture's id.
    circle : list of str
        The functions' ids, on a shortest way round.

    Returns
    -------
    nodes, edges : list of dict
        The boxes, going down, and the wires.
    title : str
        The picture's title.
    """
    nodes, edges, ids = [], [], Ids(picture)
    for row, node in enumerate(circle):
        file, name, line = db.execute("SELECT file, name, first_line FROM nodes WHERE id = ?", (node,)).fetchone()
        label = function_label(file, name)
        box = {"id": ids.new(label), "kind": "function", "label": label, "sub": f"{file.rpartition('/')[2]}:{line}"}
        box.update(lines=[line], module=module_of(file), same_as=root_box(node), pos={"x": 0, "y": row})
        nodes.append(box)
    title = f"{nodes[0]['label']} calls itself" if len(nodes) == 1 else f"{nodes[0]['label']} and {nodes[1]['label']}"
    if len(nodes) == 1:  # a wire needs two ends
        at = db.execute("SELECT min(line) FROM calls WHERE caller = ? AND to_node = ?", (circle[0], circle[0])).fetchone()[0]
        where = {"sub": lines_label(at), "lines": [at]} if at else {"sub": "from inside it", "lines": nodes[0]["lines"]}
        call = {"id": ids.new("call"), "kind": "block", "label": f"calls {nodes[0]['label']}", **where, "pos": {"x": 0, "y": 1}}
        nodes.append(call)
    for a, b in zip(nodes, nodes[1:]):
        edges.append({"from": a["id"], "to": b["id"], "kind": "next", "source": "static"})
    last = {"from": nodes[-1]["id"], "to": nodes[0]["id"], "kind": "back", "source": "static", "label": "back to the start"}
    return nodes, [*edges, last], title


class _Body:
    """
    Draws the blocks of one loop.

    Parameters
    ----------
    picture : str
        The picture's id.
    blocks : list of dict
        The loop's blocks, as `facts.blocks.loop_blocks` gives them, with ``lines``.
    inner : dict of int to str
        The ids of the function's loops, by number.
    kinds : dict of int to str
        How each of them is written.
    calls : list of tuple
        The line, name, lead, await and target of each call in the loop.
    """

    def __init__(self, picture, blocks, inner, kinds, calls):
        self.picture, self.ids, self.inner, self.kinds, self.calls = picture, Ids(picture), inner, kinds, calls
        self.blocks = _without_bare_continues(_without_bare_tries(blocks))

    def draw(self, title):
        """
        Draw them.

        Parameters
        ----------
        title : str
            What the head says.

        Returns
        -------
        nodes : list of dict
            The boxes. The way in is first, and the head after it.
        edges : list of dict
            The wires.
        """
        line = self.blocks[HEAD]["lines"][0]
        start = {"id": self.ids.new("enter"), "kind": "block", "label": "enter", "sub": f"from above L{line}"}
        start.update(tags=["exit"], pos={"x": 0, "y": 0}, lines=[line])
        places = _places(self.blocks)
        boxes = {number: self._box(number, title, places[number]) for number in self.blocks}
        nodes, extra = [start, *boxes.values()], {}
        edges = [{"from": start["id"], "to": boxes[HEAD]["id"], "kind": "next", "source": "static"}]
        taken = {(box["pos"]["x"], box["pos"]["y"]) for box in nodes}
        for number, block in self.blocks.items():
            for to, how in _ways(block):
                if to not in boxes:
                    if _leaves(block):
                        continue
                    if (number, to) not in extra:
                        extra[number, to] = self._exit(to, block, places[number], taken)
                        nodes.append(extra[number, to])
                target = extra[number, to] if to not in boxes else boxes[to]
                edges.append(_wire(boxes[number]["id"], target["id"], how, to))
        return nodes, edges

    def _box(self, number, title, place):
        """
        Make the box of a block.

        Parameters
        ----------
        number : int
            The block's number.
        title : str
            What the head says.
        place : tuple of int
            Its column and row.

        Returns
        -------
        dict
            The box.
        """
        block = self.blocks[number]
        first, last = block["lines"]
        label, words = block["kind"], block.get("text") or ""
        if number == HEAD:
            label = title
        elif label == "loop":
            label = loop_label(self.kinds[block["loop"]], words)
        elif label in ("if", "switch"):
            label = cut(f"{label} ({words})")
        elif label == "step":
            label = cut(words.removesuffix(";"))
        box = {"id": self.ids.new("head" if number == HEAD else label), "kind": "block", "label": label}
        box.update(sub=lines_label(first, last), pos={"x": place[0], "y": place[1]}, lines=list(range(first, last + 1)))
        if number == HEAD or block["kind"] == "loop":
            box["kind"] = "loop-head"
        if block["kind"] == "loop":
            box["opens"] = [f"lp-{self.inner[block['loop']]}"]
            return box
        calls = [call for call in self.calls if first <= call[0] <= last]
        tags = {tag for _, name, leads, waits, _ in calls for tag in call_tags(name, leads, waits)}
        if _leaves(block):
            tags.add("exit")
        if tags:
            box["tags"] = sorted(tags)
        targets = {call[4] for call in calls if call[4]}
        if len(targets) == 1 and number != HEAD:
            box["same_as"] = root_box(*targets)
        return box

    def _exit(self, to, block, place, taken):
        """
        Make a box for leaving the loop from a block that can also go on.

        Parameters
        ----------
        to : str
            ``out``, ``return`` or ``throw``.
        block : dict
            The block.
        place : tuple of int
            The block's column and row.
        taken : set of tuple of int
            The places that are in use. The new one is added.

        Returns
        -------
        dict
            The box, in the first free place to the right.
        """
        column, row = place[0] + 1, place[1]
        while (column, row) in taken:
            column += 1
        taken.add((column, row))
        line = block["lines"][0]
        box = {"id": self.ids.new(LEFT[to]), "kind": "block", "label": LEFT[to], "sub": f"from L{line}", "tags": ["exit"]}
        return {**box, "pos": {"x": column, "y": row}, "lines": [line]}


def _ways(block):
    """
    List the ways out of a block, each once.

    Parameters
    ----------
    block : dict
        The block.

    Returns
    -------
    list of tuple
        Where each leads, and how. Ways to the same place are one, with the ways written together.
    """
    found = {}
    for to, how in block["next"]:
        found.setdefault(to, []).append(how)
    return [(to, hows[0] if len(hows) == 1 else " or ".join(dict.fromkeys(hows))) for to, hows in found.items()]


def _leaves(block):
    """
    Tell whether a block always leaves the loop, so that it is itself the way out.

    Parameters
    ----------
    block : dict
        The block.

    Returns
    -------
    bool
        Whether its only way leads out.
    """
    return len(block["next"]) == 1 and block["next"][0][0] in LEFT and block["kind"] == "step"


def _wire(start, end, how, to):
    """
    Make a wire.

    Parameters
    ----------
    start, end : str
        The boxes' ids.
    how : str
        How the way is taken, as the block has it.
    to : int or str
        Where it leads.

    Returns
    -------
    dict
        The wire.
    """
    kind = "next"
    if to == HEAD:
        kind = "continue" if how.endswith("continue") else "back"
    wire = {"from": start, "to": end, "kind": kind, "source": "static"}
    said = SAID.get(how, how)
    if to == HEAD and how == "next":
        said = SAID["back"]
    return {**wire, "label": cut(said)} if said else wire


def _without_bare_tries(blocks):
    """
    Leave out a ``try`` that says nothing its first block can't.

    Parameters
    ----------
    blocks : list of dict
        The blocks.

    Returns
    -------
    dict of int to dict
        The blocks to draw, by number. When one block is all there is in a ``try``, what goes wrong leads on from it.
    """
    kept = {number: {**block, "next": list(block["next"])} for number, block in enumerate(blocks)}
    for number, block in enumerate(blocks):
        caught = [to for to, how in block["next"] if how == "error"]
        if block["kind"] != "try" or caught not in ([number + 2], []) or [number + 1, "next"] not in block["next"]:
            continue
        kept[number + 1]["next"] += [way for way in block["next"] if way[1] == "error"]
        del kept[number]
        for other in kept.values():
            other["next"] = [[number + 1 if to == number else to, how] for to, how in other["next"]]
    return kept


def _without_bare_continues(blocks):
    """
    Leave out a block that is only a ``continue``. The way to it becomes the way back.

    Parameters
    ----------
    blocks : dict of int to dict
        The blocks, by number.

    Returns
    -------
    dict of int to dict
        The blocks to draw.
    """
    bare = {number for number, block in blocks.items() if block["kind"] == "step" and block["text"].startswith("continue")}
    bare = {number for number in bare if blocks[number]["next"] == [[HEAD, "continue"]]}
    for block in blocks.values():
        block["next"] = [[HEAD, f"{how}: continue"] if to in bare else [to, how] for to, how in block["next"]]
    return {number: block for number, block in blocks.items() if number not in bare}


def _lengths(blocks):
    """
    Measure how much still follows each block.

    Parameters
    ----------
    blocks : dict of int to dict
        The blocks, in code order.

    Returns
    -------
    dict of int to int
        The most blocks that can come after each before the next turn.
    """
    found = {}
    for number in sorted(blocks, reverse=True):
        after = [found[to] for to, _ in blocks[number]["next"] if to in found and to != HEAD]
        found[number] = 1 + max(after, default=0)
    return found


def _places(blocks):
    """
    Give each block a column and a row.

    Parameters
    ----------
    blocks : dict of int to dict
        The blocks, in code order.

    Returns
    -------
    dict of int to tuple of int
        The column and row of each. A block is below every block that leads to it. The way on that goes furthest runs straight
        down and the others go to the right, so a loop that checks one thing after another stays narrow.
    """
    lengths = _lengths(blocks)
    rows, columns, taken = {number: 0 for number in blocks}, {HEAD: MAIN}, {(MAIN, 0)}
    for number, block in blocks.items():
        if number != HEAD:
            while (columns[number], rows[number]) in taken:
                columns[number] += 1
            taken.add((columns[number], rows[number]))
        ways = [to for to, _ in _ways(block) if to in blocks and to != HEAD]
        for aside, to in enumerate(sorted(ways, key=lambda to: -lengths[to])):
            rows[to] = max(rows[to], rows[number] + 1)
            columns[to] = min(columns.get(to, columns[number] + aside), columns[number] + aside)
    return {number: (columns[number], rows[number]) for number in blocks}
