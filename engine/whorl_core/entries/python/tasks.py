"""Work that no web request starts: the tasks of Celery and Dramatiq, what runs at set times, and the calls that hand out such work."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from .values import decorators, given, plain

LIBRARIES = re.compile(rb"\b(celery|huey|dramatiq|django\.tasks)\b", re.I)
"""What a file names when ``@task`` in it makes a task."""

TASKS = {"task", "shared_task", "actor", "periodic_task", "db_task", "db_periodic_task"}
"""What makes a function a task, by the last part of its name."""

CLOCKS = ("periodic", "cron_trigger", "run_every")
"""What a task is given that also runs at set times."""

HANDS = {"delay", "apply_async", "send", "send_with_options", "enqueue", "s", "si"}
"""What hands out a task, called on the task itself."""

BY_NAME = {"send_task", "enqueue_job"}
"""What hands out a task that it knows by name."""


def look_at_tasks(seen, values):
    """
    Note the tasks in a file, what runs at set times, and the calls that hand out a task.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    values : values.Values
        Reads the texts in it.

    Yields
    ------
    facts.seen.Clue
        ``job``, ``queue`` and ``send``, as `entries.jobs.look_at_jobs` and `entries.sends.look_at_sends` say. Each task is a queue of
        its own, which is made in the function that does the work.
    """
    code = seen.root.text
    names_one = LIBRARIES.search(code) is not None
    for function, node in seen.functions:
        for above in decorators(node) if node.type == "function_definition" else ():
            yield from _above(function, above, names_one, values)
    if b"schedule" in code:
        yield from _beats(seen.root, values)
    for function, listed in seen.calls.items():
        for _, call in listed:
            yield from _call(function, call, values)


def _above(function, above, names_one, values):
    """
    Read what stands above a function.

    Parameters
    ----------
    function : str
        The function.
    above : tree_sitter.Node
        The code after the ``@``.
    names_one : bool
        Whether the file names a library for tasks.
    values : values.Values
        Reads the texts in the file.

    Yields
    ------
    facts.seen.Clue
        As `look_at_tasks` says.
    """
    is_call = above.type == "call"
    name = dotted(above.child_by_field_name("function") if is_call else above)
    placed, named = given(above) if is_call else ([], {})
    last, line, here = name.rpartition(".")[2], [above.start_point.row + 1], [{"here": function}]
    if last == "scheduled_job" and is_call:
        yield Clue(function, None, {"is": "job", "kind": "timer", "on": _written(placed, named), "name": ""}, line, here)
    if last not in TASKS or not (names_one or last == "shared_task" or (last == "actor" and is_call)):
        return
    own = named.get("name") or named.get("actor_name") or (placed[0] if placed and plain(placed[0]) else None)
    on = values.read(own, function) if own is not None else function.rpartition("/")[2]
    yield Clue(function, None, {"is": "queue", "variable": "", "on": on, "sure": True}, line)
    yield Clue(function, None, {"is": "job", "kind": "queue", "on": on, "name": ""}, line, here)
    clock = next((named[key] for key in CLOCKS if key in named), placed[0] if "periodic" in last and placed else None)
    if clock is not None and clock.type != "none":
        yield Clue(function, None, {"is": "job", "kind": "timer", "on": _written([clock]), "name": on}, line, here)


def _beats(root, values):
    """
    Read the plan of Celery beat.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.
    values : values.Values
        Reads the texts in it.

    Yields
    ------
    facts.seen.Clue
        A ``job`` for each entry, such as ``{"task": "app.tasks.clean", "schedule": crontab(hour=3)}``.
    """
    waiting = [root]
    while waiting:
        node = waiting.pop()
        waiting.extend(reversed(node.named_children))
        if node.type != "dictionary":
            continue
        pairs = [part for part in node.named_children if part.type == "pair"]
        has = {plain(pair.child_by_field_name("key")): pair.child_by_field_name("value") for pair in pairs}
        if "task" in has and "schedule" in has:
            task = plain(has["task"]) or values.read(has["task"])
            if "${" in task:  # an object that only looks like an entry of a plan
                continue
            folder, _, name = task.rpartition(".")
            data = {"is": "job", "kind": "timer", "on": _written([has["schedule"]]), "name": name}
            yield Clue("<file>", None, data, [node.start_point.row + 1], [{"name": name, "from": f"py:{folder}"}] if folder else [])


def _call(function, call, values):
    """
    Read one call.

    Parameters
    ----------
    function : str
        The function it is in.
    call : tree_sitter.Node
        The call.
    values : values.Values
        Reads the texts in the file.

    Yields
    ------
    facts.seen.Clue
        A ``send``, or a ``job`` that it plans.
    """
    name, line = dotted(call.child_by_field_name("function")), [call.start_point.row + 1]
    holder, _, last = name.rpartition(".")
    data = {"is": "send", "call": name, "job": None}
    if last in HANDS and holder and "?" not in holder:
        yield Clue(function, None, data, line, [{"name": holder}])
    elif last in BY_NAME and given(call)[0]:
        to = values.read(given(call)[0][0], function)
        yield Clue(function, None, {**data, "to": [to, "${" not in to]}, line)
    elif last in ("add_periodic_task", "add_job") and given(call)[0]:
        placed, named = given(call)
        when, what = (placed[:1], placed[1:2]) if last == "add_periodic_task" else (placed[1:], placed[:1])
        if what and what[0].type == "call":  # clean.s()
            what = [what[0].child_by_field_name("function").child_by_field_name("object")]
        if what and what[0] is not None and what[0].type in ("identifier", "attribute") and "?" not in dotted(what[0]):
            times = {} if last == "add_periodic_task" else {key: one for key, one in named.items() if key not in ("id", "args", "kwargs")}
            job = {"is": "job", "kind": "timer", "on": _written(when, times), "name": ""}
            yield Clue(function, None, job, line, [{"name": dotted(what[0])}])


def _written(placed, named=()):
    """
    Write when something runs.

    Parameters
    ----------
    placed : list of tree_sitter.Node
        The values without a name.
    named : dict of str to tree_sitter.Node, optional
        The others.

    Returns
    -------
    str
        Such as ``crontab(hour=3)`` or ``interval, minutes=5``.
    """
    said = [plain(one) or " ".join(text(one).split()) for one in placed]
    return ", ".join([*said, *(f"{key}={' '.join(text(named[key]).split())}" for key in named)])
