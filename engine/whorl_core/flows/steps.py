"""Choose the steps of a flow that matter, from the code that runs."""

from typing import NamedTuple

from ..layout.contents import LOOP, contents
from ..layout.words import cut, function_label
from .effects import CHAINED, effect

FEW = 2
"""With so few steps, a flow says little, and the function that one of them calls is written out in its place."""

ENOUGH = 8
"""How many steps a flow has at most. About as many as fit beside each other."""

DEEPEST = 4
"""How many functions are written out inside one another."""

DOES = {"emits": "emit", "http_call": "io"}
"""What a step does whose work goes on elsewhere, by the wire that shows it."""

WEIGHTS = {"emit": 5, "loop": 4, "io": 3, "own": 2, "timer": 1, "wait": 1}
"""Which steps stay when there are too many."""


class Step(NamedTuple):
    """
    One step of a flow.

    Attributes
    ----------
    line : int
        Where it is, in its own function.
    does : str
        ``emit``, ``io``, ``timer`` or ``wait``, as `effects.effect` says. ``loop`` for a loop, ``own`` for a function of the repo.
    box : dict
        The box, without an id and a place.
    calls : str or None
        The id of the function of the repo that it calls.
    within : tuple of tuple of (str, str)
        What it is part of, from the outside in: a loop, by its box's ``opens``, or a function that is written out here.
    handed : tuple of entries.handed.Handed
        The work it hands out, when it is known to which queue or event.
    """

    line: int
    does: str
    box: dict
    calls: str | None = None
    within: tuple = ()
    handed: tuple = ()


class Exit(NamedTuple):
    """
    A way in which a flow ends.

    Attributes
    ----------
    line : int
        Where it is, in its own function.
    label, sub : str
        What its box says.
    early : bool
        Whether the flow may also go on.
    after : int
        How many steps come before it.
    """

    line: int
    label: str
    sub: str
    early: bool
    after: int


class Steps:
    """
    Reads the steps of functions.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    reaching : set of str
        The functions that reach out of the app, as `effects.reaching` gives them.
    replies : dict of str to list of rules.clues.Kept
        What `replies.look` noted, by function.
    work : dict of tuple of (str, int, str) to list of entries.handed.Handed
        What each call hands out, as `entries.handed.handed_out` gives it.
    """

    def __init__(self, db, reaching, replies, work):
        self.db, self.reaching, self.replies, self.work = db, reaching, replies, work
        self.names = {row[0]: row[1:] for row in db.execute("SELECT id, file, name FROM nodes")}
        self.inside = {}
        for node, around in db.execute("SELECT id, around FROM nodes WHERE handed IS NOT NULL ORDER BY id"):
            self.inside.setdefault(around, []).append(node)

    def of(self, node):
        """
        List what happens in a function that handles something.

        Parameters
        ----------
        node : str
            The function's id.

        Returns
        -------
        steps : list of Step
            In the order of the code. When there are only a few, the functions they call are written out.
        exits : list of Exit
            Where it may end.
        left_out : int
            How many steps there was no room for.
        """
        steps, exits, written = *self._read(node), {node}
        if not steps:
            steps = self._handed_on(node, {one.line for one in exits})
            exits = [one if one.early else one._replace(after=len(steps)) for one in exits]
        for _ in range(DEEPEST):
            place = next((at for at, step in enumerate(steps) if step.calls and step.calls not in written), None)
            if len(steps) > FEW or place is None:
                break
            called = steps[place]
            written.add(called.calls)
            inner, ends = self._read(called.calls)
            if not inner or len(steps) + len(inner) > ENOUGH + 1:
                continue
            part = (called.calls, called.box["label"])
            inner = [step._replace(within=(*called.within, part, *step.within)) for step in inner]
            final = any(not one.early for one in exits)
            # What the inner function answers is only the flow's own answer when the outer one gives none.
            ends = [one._replace(after=one.after + place, early=True) for one in ends if one.early or not final]
            grown = len(inner) - 1
            exits = [one._replace(after=one.after + grown) if one.after > place else one for one in exits]
            steps, exits = [*steps[:place], *inner, *steps[place + 1 :]], [*exits, *ends]
        return _fitted(steps, sorted(exits, key=lambda one: (one.after, one.line)))

    def _read(self, node):
        """
        List the steps and the ends of one function.

        Parameters
        ----------
        node : str
            The function's id.

        Returns
        -------
        steps : list of Step
            In the order of the code.
        exits : list of Exit
            In the order of the code.
        """
        answers, rescues = {}, set()
        for clue in self._clues(node):
            if clue.data["does"] == "rescue":
                rescues.update(clue.lines)
            elif one := self._exit(clue):
                answers[one.line] = one
        found = self._chosen(contents(self.db, node), self.names[node][0], (), rescues)
        steps = sorted(found, key=lambda step: step.line)
        lines = [step.line for step in steps]
        exits = [one._replace(after=sum(line <= one.line for line in lines)) for _, one in sorted(answers.items())]
        return _merged(steps, exits)

    def _handed_on(self, node, answers):
        """
        Find the call whose result a function returns, for when nothing in it seems to matter.

        Parameters
        ----------
        node : str
            The function's id.
        answers : set of int
            The lines where it is already known to answer.

        Returns
        -------
        list of Step
            One step, or none.
        """
        asked = [clue for clue in self.replies.get(node, ()) if clue.data["does"] == "ask" and clue.lines[0] not in answers]
        names = {(clue.data["call"], clue.lines[0]) for clue in asked}
        for item in contents(self.db, node):
            if item.call and (item.call[0], item.box["lines"][0]) in names and item.call[1] not in ("builtin", "package"):
                return [self._step(item, "own", ())]
        return []

    def _clues(self, node):
        """
        List what was noted in a function and in the functions that it hands to a call.

        Parameters
        ----------
        node : str
            The function's id.

        Yields
        ------
        rules.clues.Kept
            What `replies.look` noted.
        """
        yield from self.replies.get(node, ())
        for inner in self.inside.get(node, ()):
            yield from self._clues(inner)

    def _exit(self, clue):
        """
        Read a place where the flow may end.

        Parameters
        ----------
        clue : rules.clues.Kept
            What `replies.look` noted.

        Returns
        -------
        Exit or None
            The end. None for a call of a function that doesn't answer.
        """
        data = clue.data
        if data["does"] == "ask":
            kind, node = clue.leads[0][:2] if clue.leads else (None, None)
            answers = [one.data for one in self.replies.get(node, ()) if "when" not in one.data] if kind == "function" else []
            answers = [one for one in answers if one["does"] in ("reply", "redirect")]
            if not answers:
                return None
            data = {**answers[0], **{key: data[key] for key in ("when",) if key in data}}
        label = {"redirect": "Redirect", "throw": f"Throw {data.get('error', '')}"}.get(data["does"], "Reply")
        if data["status"] and data["does"] != "redirect":
            label = f"Reply {data['status']}"
        when = data.get("when")
        why = {None: "", "": "", "catch": "when something fails · "}.get(when, f"if {when} · ")
        return Exit(clue.lines[0], label, f"{why}L{clue.lines[0]}", when is not None or data["does"] == "throw", 0)

    def _chosen(self, items, file, within, rescues):
        """
        Leave out what neither reaches out of the app nor is waited for, and what only runs when something fails.

        Parameters
        ----------
        items : list of layout.contents.Item
            What is in the function.
        file : str
            The function's file.
        within : tuple of tuple of (str, str)
            The loops they are in.
        rescues : set of int
            The lines of the calls in a ``catch``.

        Yields
        ------
        Step
            The ones that matter.
        """
        waited = False
        for item in items:
            if item.weight == LOOP:
                step = self._step(item, "loop", within)
                steps = list(self._chosen(item.children, file, (*within, ("loop", step.box["opens"][0])), rescues))
                yield from [step, *steps] if steps else []
            elif item.call and item.box["lines"][0] not in rescues:
                name, leads, waits = item.call[0], item.call[1], item.call[2] or waited
                # In await send().catch(…), it is send() that is waited for. It comes right after.
                waited = bool(waits and CHAINED.search(name))
                handed = self.work.get((file, item.box["lines"][0], name))
                does = DOES[handed[0].way] if handed else None if waited else effect(name, leads, waits)
                step = self._step(item, does, within)
                if handed:
                    step = _handing(step, handed)
                if step.calls:
                    step = step._replace(does="own" if step.calls in self.reaching or waits else None)
                if step.does:
                    yield step
                if not name.endswith(".catch"):
                    yield from self._chosen(item.children, file, within, rescues)

    def _step(self, item, does, within):
        """
        Make a step.

        Parameters
        ----------
        item : layout.contents.Item
            A loop or a call.
        does : str or None
            What it does, as `Step` says.
        within : tuple of tuple of (str, str)
            The loops it is in.

        Returns
        -------
        Step
            The step. A function of the repo is named without its class, so that the name can be read.
        """
        box = {key: value for key, value in item.box.items() if key not in ("inner", "same_as")}
        link, target = item.box.get("same_as", "").partition("#")[0], None
        if does == "loop":
            box["opens"] = box.get("opens", [link])
        elif link.startswith("fn-"):
            target = link.removeprefix("fn-")
            box["label"] = function_label(*self.names[target]).rpartition(".")[2]
        box["label"] = box["label"].removeprefix("this.")
        return Step(box["lines"][0], does, box, target, within)


def _handing(step, handed):
    """
    Say on a step where the work goes that it hands out.

    Parameters
    ----------
    step : Step
        The step.
    handed : list of entries.handed.Handed
        The work.

    Returns
    -------
    Step
        The step, with the queue and the job in its second line.
    """
    names = dict.fromkeys(f"{one.to} · {one.job}" if one.job not in ("", one.to) else one.to for one in handed)
    box = {**step.box, "sub": cut(", ".join(names)), "tags": [step.does]}
    return step._replace(box=box, calls=None, handed=tuple(handed))


def _fitted(steps, exits):
    """
    Leave out the steps that matter least when there are too many.

    Parameters
    ----------
    steps : list of Step
        The steps.
    exits : list of Exit
        The ends.

    Returns
    -------
    steps : list of Step
        At most `ENOUGH`.
    exits : list of Exit
        The ends, with the new number of steps before each.
    left_out : int
        How many aren't there.
    """
    ranked = sorted(range(len(steps)), key=lambda at: (-WEIGHTS[steps[at].does], at))
    chosen = set(ranked[:ENOUGH])
    exits = [one._replace(after=sum(at < one.after for at in chosen)) for one in exits]
    return [steps[at] for at in sorted(chosen)], exits, len(steps) - len(chosen)


def _merged(steps, exits):
    """
    Make one step of the same call written several times in a row.

    Parameters
    ----------
    steps : list of Step
        The steps.
    exits : list of Exit
        The ends.

    Returns
    -------
    steps : list of Step
        The steps, each with all its lines.
    exits : list of Exit
        The ends, with the new number of steps before each.
    """
    kept, place = [], [0]
    for step in steps:
        last = kept[-1] if kept else None
        same = last and (last.box["label"], last.within) == (step.box["label"], step.within)
        if same and last.does != "loop" and _where(last) == _where(step):
            box = {**last.box, "lines": [*last.box["lines"], *step.box["lines"]]}
            if not step.handed:
                box["sub"] = f"{len(box['lines'])} times, from L{box['lines'][0]}"
            kept[-1] = last._replace(box=box)
        else:
            kept.append(step)
        place.append(len(kept))
    return kept, [one._replace(after=place[one.after]) for one in exits]


def _where(step):
    """
    Say where the work of a step goes.

    Parameters
    ----------
    step : Step
        The step.

    Returns
    -------
    list of tuple of (str, str)
        Each queue and job.
    """
    return [(one.to, one.job) for one in step.handed]
