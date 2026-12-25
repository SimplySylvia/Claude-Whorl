"""Work that no web request starts: what a queue hands out, and what runs at set times."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unquoted, unwrapped
from .nest import LIBRARY, decorators, pairs
from .runs import runs

HANDS = re.compile(r"regist|worker|consum|process|queue|job|schedul|cron", re.I)
"""What a function is called that may be handed the code for a queue, so that not every call has to be kept."""

NEST = {"Process": "queue", "Cron": "timer", "Interval": "timer", "Timeout": "timer"}
"""What starts the method below each of these decorators of NestJS."""

LONGEST = 80
"""How much of the code is told that stands where a queue's name or a schedule should."""


def look_at_jobs(seen):
    """
    Note the code that a queue or a clock starts.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``job``: some code of the ``kind`` ``queue`` or ``timer`` runs ``on`` a queue, an event or a schedule. ``name`` is what
        the job is called itself, if anything. When the function around it is handed the code or the queue's name, ``code`` and
        ``said`` are the numbers of those parameters. With ``held``, the first of the names is the variable that holds the queue.
        With ``made``, the last of the names is only the function that makes the code.
        ``queue``: a ``variable`` holds the queue ``on``. ``hand``: a function is called that may start a worker, with
        what the code ``says`` for each argument, and how many of the names each ``has``, with ``made`` as above.
    """
    file = _File(seen)
    if LIBRARY in file.code:
        yield from file.in_classes()
    for function, listed in seen.calls.items():
        for _, call in listed:
            yield from file.call(function, call)


class _File:
    """
    The jobs of one file.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    """

    def __init__(self, seen):
        self.seen = seen
        self.code = text(seen.root)
        self.functions = {node.id: name for name, node in seen.functions}
        self.nodes = dict(seen.functions)
        self.uses = {name for name in ("bull", "bullmq", "cron", "node-cron") if re.search(f"""['"]{name}['"]""", self.code)}
        self.uses |= {"trigger.dev"} if "@trigger.dev/sdk" in self.code else set()
        self.constants = dict(_constants(seen.root))

    def in_classes(self):
        """
        Read what stands above the classes and methods of NestJS.

        Yields
        ------
        facts.seen.Clue
            A ``job`` for each method that a queue or a clock starts.
        """
        for function, node in self.seen.functions:
            if node.type != "method_definition" or node.parent.type != "class_body":
                continue
            above, here = decorators(node), [{"here": function}]
            for name in [name for name in above if name in ("Cron", "Interval", "Timeout")]:
                yield Clue(function, None, self.timer(name, given(above[name])), [above[name].start_point.row + 1], here)
            queue = decorators(node.parent.parent).get("Processor")
            its_own = "Process" in above
            if queue is None or not (its_own or text(node.child_by_field_name("name")) == "process"):
                continue
            what = above["Process"] if its_own else queue
            name = self.named(given(what)) if its_own else ""
            data = {"is": "job", "kind": "queue", "on": self.named(given(queue)), "name": name}
            yield Clue(function, None, data, [what.start_point.row + 1], here)

    def call(self, function, call):
        """
        Read one call.

        Parameters
        ----------
        function : str
            The function it is in.
        call : tree_sitter.Node
            The call.

        Yields
        ------
        facts.seen.Clue
            As `look_at_jobs` says.
        """
        name, handed, lines = dotted(called(call)), given(call), [call.start_point.row + 1]
        last = name.rpartition(".")[2]
        if not handed:
            return
        if call.type == "new_expression":
            yield from self._made(function, call, last, handed, lines)
        elif last == "process" and len(handed) < 4:
            code = runs(handed[-1], self.functions)
            held = unwrapped(called(call)).child_by_field_name("object") if "." in name else None
            if code and held is not None and "?" not in name:
                data = {"is": "job", "kind": "queue", "name": self.said(handed[0]) if _is_name(handed) else "", "held": True}
                yield Clue(function, None, data, lines, [{"name": dotted(held)}, *code])
        elif last == "schedule" and "node-cron" in self.uses and len(handed) > 1:
            yield self._job(function, "timer", self.said(handed[0]), "", handed[1], lines)
        elif name == "CronJob.from" and "cron" in self.uses and handed[0].type == "object":
            has = pairs(handed[0])
            if "cronTime" in has and "onTick" in has:
                yield self._job(function, "timer", self.said(has["cronTime"]), "", has["onTick"], lines)
        elif last == "createFunction" and handed[0].type == "object" and "id" in pairs(handed[0]):
            yield from self._inngest(function, handed, lines)
        elif name in ("task", "schemaTask", "schedules.task") and "trigger.dev" in self.uses and handed[0].type == "object":
            yield from self._trigger(function, pairs(handed[0]), lines)
        elif HANDS.search(name) and "?" not in name:
            code = [[*runs(part, self.functions), *_maker(part)] for part in handed]
            if any(code):
                data = {"is": "hand", "says": [self.said(part) for part in handed], "has": [len(part) for part in code]}
                data["made"] = [len(_maker(part)) for part in handed]
                yield Clue(function, None, data, lines, [{"name": name}, *(one for part in code for one in part)])

    def _made(self, function, call, name, handed, lines):
        """
        Read a ``new …``.

        Parameters
        ----------
        function : str
            The function it is in.
        call : tree_sitter.Node
            The code.
        name : str
            What is made.
        handed : list of tree_sitter.Node
            What it is given.
        lines : list of int
            Where it is.

        Yields
        ------
        facts.seen.Clue
            As `look_at_jobs` says.
        """
        if name == "Worker" and "bullmq" in self.uses and len(handed) > 1:
            yield self._job(function, "queue", self.said(handed[0]), "", handed[1], lines, handed[0])
        elif name == "CronJob" and "cron" in self.uses and len(handed) > 1:
            yield self._job(function, "timer", self.said(handed[0]), "", handed[1], lines)
        elif name in ("Queue", "Bull") and "bull" in self.uses:
            around = call.parent
            while unwrapped(around) == call:
                around = around.parent
            if around.type == "variable_declarator":
                variable = text(around.child_by_field_name("name"))
                yield Clue(function, None, {"is": "queue", "variable": variable, "on": self.said(handed[0])}, lines)

    def _job(self, function, kind, on, name, code, lines, queue=None):
        """
        Say that some code is started from outside.

        Parameters
        ----------
        function : str
            The function that sets it up.
        kind : str
            ``queue`` or ``timer``.
        on : str
            The queue, the event or the schedule.
        name : str
            What the job is called.
        code : tree_sitter.Node
            What runs.
        lines : list of int
            Where it is set up.
        queue : tree_sitter.Node, optional
            Where the queue's name stands.

        Returns
        -------
        facts.seen.Clue
            The ``job``.
        """
        names = runs(code, self.functions)
        data = {"is": "job", "kind": kind, "on": on, "name": name}
        node = self.nodes.get(function)
        listed = node.child_by_field_name("parameters") if node is not None else None
        given_to = [text(part.child_by_field_name("pattern")) for part in _parameters(listed)]
        theirs = [given_to.index(one["name"]) for one in names if one.get("name") in given_to]
        if theirs:
            data["code"] = theirs[0]
        if queue is not None and text(unwrapped(queue)) in given_to:
            data["said"] = given_to.index(text(unwrapped(queue)))
        if maker := _maker(code):
            data["made"] = 1
        return Clue(function, None, data, lines, [*names, *maker])

    def _inngest(self, function, handed, lines):
        """
        Read a function of Inngest.

        Parameters
        ----------
        function : str
            The function it is made in.
        handed : list of tree_sitter.Node
            Its settings, what starts it in older versions, and the code.
        lines : list of int
            Where it is.

        Yields
        ------
        facts.seen.Clue
            A ``job`` for each event and schedule that starts it.
        """
        has = pairs(handed[0])
        starts = unwrapped(handed[1] if len(handed) > 2 else has.get("triggers"))
        listed = starts.named_children if starts is not None and starts.type == "array" else [starts]
        for one in [one for one in listed if one is None or one.type != "comment"]:
            kind, on = "queue", self.said(has["id"]) if one is None else self.said(one)
            if one is not None and one.type == "object":
                by = pairs(one)
                kind = "timer" if "cron" in by else "queue"
                on = self.said(by.get("cron") or by.get("event") or one)
            yield self._job(function, kind, on, self.said(has["id"]), handed[-1], lines)

    def _trigger(self, function, has, lines):
        """
        Read a task of Trigger.dev.

        Parameters
        ----------
        function : str
            The function it is made in.
        has : dict of str to tree_sitter.Node
            Its settings.
        lines : list of int
            Where it is.

        Yields
        ------
        facts.seen.Clue
            The ``job``. A task without a schedule has a queue of its own.
        """
        if "id" not in has:
            return
        kind, on = ("timer", self.said(has["cron"])) if "cron" in has else ("queue", self.said(has["id"]))
        name = self.said(has["id"]) if kind == "timer" else ""
        if "run" in has:
            yield self._job(function, kind, on, name, has["run"], lines)
            return
        method = [one for one in has.values() if one.type == "method_definition" and one.id in self.functions]
        names = [{"here": self.functions[one.id]} for one in method if text(one.child_by_field_name("name")) == "run"]
        yield Clue(function, None, {"is": "job", "kind": kind, "on": on, "name": name}, lines, names)

    def said(self, node):
        """
        Read a queue's name or a schedule.

        Parameters
        ----------
        node : tree_sitter.Node
            The value.

        Returns
        -------
        str
            The text. That of a constant of this file when a name stands for one. Else the code, in one line.
        """
        node = unwrapped(node)
        if node.type == "identifier" and text(node) in self.constants:
            return self.constants[text(node)]
        return unquoted(node) if node.type == "string" else " ".join(text(node).split())[:LONGEST]

    def named(self, handed):
        """
        Read the name that a decorator is given.

        Parameters
        ----------
        handed : list of tree_sitter.Node
            A name, or an object with a ``name``, or nothing.

        Returns
        -------
        str
            The name. Empty when there is none.
        """
        if handed and handed[0].type == "object":
            name = pairs(handed[0]).get("name")
            return self.said(name) if name is not None else ""
        return self.said(handed[0]) if handed and handed[0].type != "number" else ""

    def timer(self, name, handed):
        """
        Read ``@Cron``, ``@Interval`` or ``@Timeout``.

        Parameters
        ----------
        name : str
            Which.
        handed : list of tree_sitter.Node
            What it is given.

        Returns
        -------
        dict
            The data of the ``job``.
        """
        own = ""
        if name == "Cron":
            on = self.said(handed[0]) if handed else ""
            own = self.named(handed[1:]) if len(handed) > 1 and handed[1].type == "object" else ""
        else:
            on = f"{'every' if name == 'Interval' else 'once after'} {self.said(handed[-1]) if handed else '?'} ms"
            own = self.said(handed[0]) if len(handed) > 1 else ""
        return {"is": "job", "kind": "timer", "on": on, "name": own}


def _constants(root):
    """
    List the constants at the top of a file that hold a text.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Yields
    ------
    name, value : str
        For ``process.env.TIME || "0 3 * * *"``, the value is the part that counts when nothing is set.
    """
    for part in root.named_children:
        declared = part.child_by_field_name("declaration") if part.type == "export_statement" else part
        if declared is None or declared.type != "lexical_declaration":
            continue
        for item in declared.named_children:
            value = unwrapped(item.child_by_field_name("value")) if item.type == "variable_declarator" else None
            if value is not None and value.type == "binary_expression" and field(value, "operator") in ("||", "??"):
                value = unwrapped(value.child_by_field_name("right"))
            if value is not None and value.type == "string":
                yield text(item.child_by_field_name("name")), unquoted(value)


def _parameters(listed):
    """
    List the parameters of a function that have a name.

    Parameters
    ----------
    listed : tree_sitter.Node or None
        What stands between its brackets.

    Returns
    -------
    list of tree_sitter.Node
        In order.
    """
    return [part for part in listed.named_children if part.child_by_field_name("pattern")] if listed is not None else []


def _maker(node):
    """
    Name the function that makes the code, as in ``createSender(mails)``.

    Parameters
    ----------
    node : tree_sitter.Node
        Where the code of a job stands.

    Returns
    -------
    list of dict
        One name to follow, or none when it isn't a call. It only counts when nothing the call is given turns out to be a function.
    """
    node = unwrapped(node)
    name = dotted(called(node)) if node.type == "call_expression" else "?"
    return [] if "?" in name else [{"name": name}]


def _is_name(handed):
    """
    Tell whether ``queue.process(…)`` starts with the name of a job.

    Parameters
    ----------
    handed : list of tree_sitter.Node
        What it is given.

    Returns
    -------
    bool
        Whether it does. A number alone says how many jobs run at once.
    """
    return len(handed) > 2 or (len(handed) == 2 and handed[0].type in ("string", "template_string", "member_expression"))
