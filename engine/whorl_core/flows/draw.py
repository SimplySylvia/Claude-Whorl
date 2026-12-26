"""Draw a flow: the way in, the steps that matter beside each other, and below them where it may end sooner."""

from ..layout.contents import module_of
from ..layout.words import Ids, cut, function_label
from ..store.ids import place_id

MOST_EXITS = 3
"""How many ends are drawn below one step."""

WIDE = 5
"""How many boxes stand beside each other before a flow goes on below, so that its words can be read. The last line may have one more."""

MOST_FIRST = 3
"""How many functions that run before the handler are drawn."""

MOST_RUNS = 3
"""With more functions than this, they are what a way in chooses from, as with tRPC, and not what runs one after the other."""

MOST_CHOICES = 6
"""How many of those are drawn."""

MOST_WORKERS = 2
"""How many of the workers that pick up the work of one step have a box each. With more, they share one."""


def title_of(entry, names):
    """
    Name a flow.

    Parameters
    ----------
    entry : entries.find.Entry
        Where work enters.
    names : dict of str to tuple of (str, str)
        The file and the name of every function, by its id.

    Returns
    -------
    str
        For example ``GET /users/:id``, ``mails · send`` for a queue and one of its jobs, or ``cleanUp() · 0 3 * * *``.
    """
    if entry.kind == "route":
        return f"{entry.method} {entry.path}"
    if entry.kind == "queue":
        return f"{entry.path} · {entry.method}" if entry.method not in ("", entry.path) else entry.path
    runs = function_label(*names[entry.runs[0]]) if entry.runs else "timer"
    return f"{entry.method or runs} · {entry.path}"


def flow_id(entry):
    """
    Make the id of a flow's picture.

    Parameters
    ----------
    entry : entries.find.Entry
        Where work enters.

    Returns
    -------
    str
        The id. It stays the same when the code only moves within its file.
    """
    return f"flow-{place_id(chr(0).join((entry.kind, entry.method, entry.path, entry.file)))}"


class Flows:
    """
    Draws the flows of a repo.

    Parameters
    ----------
    steps : steps.Steps
        Reads the steps of a function.
    names : dict of str to tuple of (str, str)
        The file and the name of every function, by its id.
    shown_in : dict of str to str
        The function whose picture shows each function's code, as `layout.contents.owners` gives it.
    drawn : set of str
        The functions that have a picture.
    pictures : dict of entries.find.Entry to str
        The id of every flow's picture.
    """

    def __init__(self, steps, names, shown_in, drawn, pictures):
        self.steps, self.names, self.shown_in, self.drawn, self.pictures = steps, names, shown_in, drawn, pictures

    def draw(self, entry, picture):
        """
        Draw one flow.

        Parameters
        ----------
        entry : entries.find.Entry
            Where work enters.
        picture : str
            The picture's id.

        Returns
        -------
        dict
            ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
        """
        steps, exits, left_out = [], [], 0
        choices = entry.runs if len(entry.runs) > MOST_RUNS else ()
        for node in () if choices else entry.runs:
            more, ends, hidden = self.steps.of(node)
            exits += [one._replace(after=one.after + len(steps)) for one in ends]
            steps, left_out = [*steps, *more], left_out + hidden
        seed = f"{entry.file}:{entry.line}"
        graph = {"id": picture, "title": title_of(entry, self.names), "layer": "L1", "kind": "flow", "seed": seed}
        notes = [f"{left_out} smaller step{'s' if left_out > 1 else ''} not drawn"] if left_out else []
        if not entry.runs:
            notes.append("its code couldn't be followed")
        drawing = _Drawing(picture)
        place = seed.rpartition("/")[2]
        box = {"kind": "step", "label": cut(graph["title"]), "sub": place, "tags": ["entry"], "module": module_of(entry.file)}
        drawing.next({**box, "lines": [entry.line], **self._opens(entry.runs[0] if entry.runs else None)}, "entry")
        for node in entry.before[:MOST_FIRST]:
            drawing.next({"kind": "function", **self._function(node), "sub": "runs first"})
        if more := entry.before[MOST_FIRST:]:
            notes.append(f"{len(more)} more function{'s run' if len(more) > 1 else ' runs'} first")
        if choices:
            drawing.beside([{"kind": "function", **self._function(node), "sub": "may run"} for node in choices[:MOST_CHOICES]])
            notes.append(f"runs one of {len(choices)} functions")
        else:
            self._place(drawing, steps, exits, entry.kind == "route")
        if notes:
            graph["note"] = " · ".join(notes)
        if drawing.regions:
            graph["regions"] = drawing.regions
        return {"graph": graph, "nodes": drawing.finished(), "edges": drawing.edges}

    def _place(self, drawing, steps, exits, answers):
        """
        Put the steps beside each other, and the ends where they belong.

        Parameters
        ----------
        drawing : _Drawing
            The picture so far.
        steps : list of steps.Step
            The steps.
        exits : list of steps.Exit
            The ends.
        answers : bool
            Whether someone waits for a reply.
        """
        early = {}
        for one in exits:
            if one.early:
                early.setdefault(one.after, []).append(one)
        drawing.below(early.get(0, ()))
        for number, step in enumerate(steps, 1):
            drawing.step({**step.box, **self._opens(step.calls)}, step)
            for one in step.handed:
                drawing.hand_over(self._workers(one), one)
            drawing.below(early.get(number, ()))
        drawing.close_loops()
        last = list({one.label: one for one in exits if not one.early}.values())
        if answers and not last:
            drawing.next({"kind": "step", "label": "Reply", "tags": ["exit"]})
        elif last:
            boxes = [{"kind": "step", "label": one.label, "sub": one.sub, "lines": [one.line], "tags": ["exit"]} for one in last]
            drawing.beside(boxes[:MOST_EXITS])

    def _workers(self, handed):
        """
        Make the boxes of what picks up some work.

        Parameters
        ----------
        handed : entries.handed.Handed
            The work.

        Returns
        -------
        list of dict
            A box for each worker, which opens its flow. One for all of them when there are more than `MOST_WORKERS`.
        """
        found = handed.picked_up
        if len(found) > MOST_WORKERS:
            names = ", ".join(entry.method or entry.path for entry in found)
            opens = [self.pictures[entry] for entry in found]
            return [{"kind": "flow", "label": f"One of {len(found)} workers", "sub": cut(names), "opens": opens}]
        boxes = []
        for entry in found:
            name = title_of(entry, self.names) if entry.kind == "route" else entry.method or entry.path
            box = {"kind": "flow", "label": cut(name), "sub": f"{entry.file.rpartition('/')[2]}:{entry.line}"}
            boxes.append({**box, "opens": [self.pictures[entry]], "module": module_of(entry.file)})
        return boxes

    def _function(self, node):
        """
        Make the box of a function.

        Parameters
        ----------
        node : str
            The function's id.

        Returns
        -------
        dict
            Its label, its module and what it opens.
        """
        file, name = self.names[node]
        return {"label": function_label(file, name), "module": module_of(file), **self._opens(node)}

    def _opens(self, node):
        """
        Say which picture shows a function.

        Parameters
        ----------
        node : str or None
            The function's id.

        Returns
        -------
        dict
            ``opens``, or nothing when there is no such picture.
        """
        shown = self.shown_in.get(node)
        return {"opens": [f"fn-{shown}"]} if shown in self.drawn else {}


class _Drawing:
    """
    The boxes and wires of one flow.

    Parameters
    ----------
    picture : str
        The picture's id.

    Attributes
    ----------
    edges, regions : list of dict
        The wires and the frames drawn so far, as graph.json holds them.
    """

    def __init__(self, picture):
        self.ids, self.edges, self.regions, self.boxes = Ids(picture), [], [], []
        self.picture, self.last, self.column, self.under, self.placed = picture, None, -1, 0, []

    def next(self, box, name=None):
        """
        Put a box beside the last one, with a wire to it.

        Parameters
        ----------
        box : dict
            The box, without an id and a place.
        name : str, optional
            What to make its id of. By default, its label.

        Returns
        -------
        str
            Its id.
        """
        self.column, self.under = self.column + 1, 0
        before, self.last = self.last, self._add(box, 0, name)
        if before:
            self._wire(before, self.last)
        return self.last

    def step(self, box, step):
        """
        Put a step beside the last one, and in the frame of the function it is part of.

        Parameters
        ----------
        box : dict
            Its box.
        step : steps.Step
            The step.
        """
        made = self.next(box)
        self.placed.append((made, step))
        written = [part for part in step.within if part[0] != "loop"]
        if not written:
            return
        name = " › ".join(label for _, label in written)
        frame = self.regions[-1] if self.regions and self.column % WIDE else None  # a frame ends with its row
        frame = frame if frame and frame["title"] == name else None
        if frame is None:
            frame = {"id": f"in-{len(self.regions) + 1}", "title": name, "nodes": [], "source": "written out here"}
            self.regions.append(frame)
        frame["nodes"].append(made)

    def hand_over(self, workers, handed):
        """
        Put what picks up the work of the last step below it.

        Parameters
        ----------
        workers : list of dict
            The boxes, without an id and a place. For this flow itself, a wire leads back to its start.
        handed : entries.handed.Handed
            The work.
        """
        more = {"topic": handed.to} if handed.way == "emits" else {}
        for box in workers:
            if box["opens"] == [self.picture]:
                self._wire(self.last, self.boxes[0][2]["id"], handed.way, **more)
            else:
                self.under += 1
                self._wire(self.last, self._add(box, self.under), handed.way, **more)

    def below(self, exits):
        """
        Put ends below the last box.

        Parameters
        ----------
        exits : iterable of steps.Exit
            The ends. The same one written several times gets one box.
        """
        together = {}
        for one in exits:
            together.setdefault(one.label, []).append(one)
        boxes = []
        for label, same in together.items():
            sub = same[0].sub if len(same) == 1 else f"{len(same)} places, from L{same[0].line}"
            boxes.append({"kind": "step", "label": label, "sub": sub, "lines": [one.line for one in same], "tags": ["exit"]})
        if len(boxes) > MOST_EXITS:
            rest = boxes[MOST_EXITS - 1 :]
            lines = sorted(line for box in rest for line in box["lines"])
            more = {"kind": "step", "label": f"{len(rest)} other ends", "sub": ", ".join(box["label"] for box in rest)}
            boxes = [*boxes[: MOST_EXITS - 1], {**more, "sub": cut(more["sub"]), "lines": lines, "tags": ["exit"]}]
        for row, box in enumerate(boxes, self.under + 1):
            self._wire(self.last, self._add(box, row))

    def beside(self, boxes):
        """
        Put boxes beside the last one, one below the other, each with a wire to it.

        Parameters
        ----------
        boxes : list of dict
            The boxes, without an id and a place.
        """
        self.column += 1
        for row, box in enumerate(boxes):
            self._wire(self.last, self._add(box, row))

    def close_loops(self):
        """Draw a wire from the last step in each loop back to its start."""
        for made, step in self.placed:
            if step.does != "loop":
                continue
            key = "loop", step.box["opens"][0]
            inside = [other for other, one in self.placed if key in one.within]
            if inside:
                self._wire(inside[-1], made, "back", label="next one")

    def finished(self):
        """
        Give every box its place, now that it is known how many ends hang below each row.

        Returns
        -------
        list of dict
            The boxes, as graph.json holds them.
        """
        lines = {column: column // WIDE for column in range(self.column + 1)}
        if self.column and self.column % WIDE == 0:
            lines[self.column] -= 1  # the last box doesn't go on a line of its own
            last, before = self.regions[-1:], self.regions[-2:-1]
            if last and before and last[0]["nodes"] == [self.last] and self.placed[-2][0] in before[0]["nodes"]:
                if last[0]["title"] == before[0]["title"]:
                    before[0]["nodes"] += self.regions.pop()["nodes"]
        tops, top = {}, 0
        for line in sorted(set(lines.values())):
            tops[line] = top
            top += 1 + max(row for column, row, _ in self.boxes if lines[column] == line)
        places = {column: (column - line * WIDE, tops[line]) for column, line in lines.items()}
        return [{**box, "pos": {"x": places[column][0], "y": places[column][1] + row}} for column, row, box in self.boxes]

    def _add(self, box, row, name=None):
        """
        Add a box in the column that was last begun.

        Parameters
        ----------
        box : dict
            The box, without an id and a place.
        row : int
            How far it hangs below the steps.
        name : str, optional
            What to make its id of. By default, its label.

        Returns
        -------
        str
            Its id.
        """
        made = self.ids.new(name or box["label"])
        self.boxes.append((self.column, row, {"id": made, **box}))
        return made

    def _wire(self, start, end, kind="next", **more):
        """
        Add a wire.

        Parameters
        ----------
        start, end : str
            The boxes.
        kind : str, optional
            ``next``, ``back`` or ``emits``.
        **more : str
            Its ``label`` or ``topic``.
        """
        self.edges.append({"from": start, "to": end, "kind": kind, "source": "static", **more})
