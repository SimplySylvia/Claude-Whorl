"""Note the calls that a function makes each time it runs, so that a rule can tell which work always leads to more."""

import re

from ..entries.nest import pairs
from ..entries.texts import NAMES_IT
from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, is_awaited, text, unwrapped
from ..facts.variables import FUNCTIONS
from ..layout.words import EVERYDAY

MAY_QUEUE = re.compile(rb"queue|inngest|\.\w*trigger\w*\(|@Process\b", re.I)
"""What stands in a file that has to do with handing work on. The others aren't looked at."""

SENDS = re.compile(r"(add|addBulk|send|sendEvent|(batchT|t)rigger\w*)$")
"""How a call ends that may hand work on."""

COUNTS = re.compile(r"\w*(attempt|retr(y|ies)|tries|count|hops?|depth)\w*", re.I)
"""Names of a value that counts how often work came round."""

HOLDS = {"delay", "repeat", "jobId", "idempotencyKey", "deduplication", "debounce", "startAfter"}
"""Options that slow the work down, or let the queue drop what it has already."""

WAITS = re.compile(r"(sleep|wait|delay|pause|backoff|setTimeout)\w*$", re.I)
"""How a call ends that lets time pass."""

SMALL = re.compile(r"(console|log|logger|Math|JSON|Object|Date|expect|vi|jest|describe|it|test)\b", re.I)
"""How calls start that never lead to more work. Those of tests are left out too."""

JOB_NAME = re.compile(r"(job|task|event|message|msg)\w*\.name", re.I)
"""How code asks which job it was given."""

LEAVES = {"return_statement", "throw_statement", "break_statement", "continue_statement"}
"""What leads past the code that follows."""

LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement"}


def look_at_surely(seen, texts):
    """
    Note which calls of each function no condition decides about.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    texts : texts.Texts
        Reads the names in it.

    Yields
    ------
    facts.seen.Clue
        For each call its number, ``always`` or ``fails`` for one that is only made after an error, whether the function
        waits for it, and which jobs it is made for: each a name as `Texts.read` gives it, and whether it is that job or any other.
        A call that hands on work with a delay, a count or a name of its own isn't there.
    """
    if not MAY_QUEUE.search(seen.root.text):
        return
    for function, node in seen.functions:
        body = node.child_by_field_name("body")
        if body is None or not seen.calls.get(function) or node.type.startswith("generator"):
            continue
        reader = _Reader(texts, text(body))
        reader.read(body, "always", ())
        numbers = {call.id: number for number, call in seen.calls[function]}
        found = [[numbers[call.id], how, _is_kept(call), jobs] for call, how, jobs in reader.found if call.id in numbers]
        if found:
            yield Clue(function, None, {"calls": found})


class _Reader:
    """
    Goes through the code of one function in the order in which it runs.

    Parameters
    ----------
    texts : texts.Texts
        Reads the names in the file.
    code : str
        The code of the function.
    """

    def __init__(self, texts, code):
        self.texts, self.code, self.found = texts, code, []

    def read(self, node, how, jobs):
        """
        Gather the calls that surely run when some code does.

        Parameters
        ----------
        node : tree_sitter.Node
            The code.
        how : str
            ``always``, or ``fails`` for code that runs after an error.
        jobs : tuple
            Which jobs it runs for.

        Returns
        -------
        tuple or None
            Which jobs the code after it runs for. None when it may not run, or only after a while.
        """
        kind = node.type
        if kind in FUNCTIONS or kind in ("class_declaration", "class"):
            return jobs
        if kind in ("if_statement", "ternary_expression"):
            return self._branch(node, how, jobs)
        if kind == "switch_statement":
            return self._switch(node, how, jobs)
        if kind == "try_statement":
            return self._try(node, how, jobs)
        if kind in LOOPS:
            return None if _may_leave(node) else jobs
        parts = node.named_children
        if kind == "binary_expression" and field(node, "operator") in ("&&", "||", "??"):
            parts = parts if field(node, "operator") == "&&" and self._is_queue(field(node, "left")) else parts[:1]
        for part in parts:
            jobs = self.read(part, how, jobs)
            if jobs is None:
                return None
        if kind == "call_expression":
            name = dotted(called(node))
            if WAITS.search(name):
                return None
            small = SMALL.match(name) or name.rpartition(".")[2] in EVERYDAY - {"add", "then", "catch", "finally"}
            if not small and not (SENDS.search(name) and self._is_held(node)):
                self.found.append((node, how, jobs))
        return None if kind in LEAVES else jobs

    def _branch(self, node, how, jobs):
        """
        Read an ``if`` or an ``a ? b : c``.

        Parameters
        ----------
        node : tree_sitter.Node
            The branch.
        how : str
            As in `read`.
        jobs : tuple
            As in `read`.

        Returns
        -------
        tuple or None
            As in `read`.
        """
        asks, then = unwrapped(node.child_by_field_name("condition")), node.child_by_field_name("consequence")
        other = node.child_by_field_name("alternative")
        if self._is_queue(text(asks).lstrip("!")):
            there = other if text(asks).startswith("!") else then
            return self.read(there, how, jobs) if there is not None else jobs
        self.read(asks, how, jobs)
        name, same = self._job(asks)
        if name is None:
            return None if _may_leave(node) else jobs
        for side, is_it in ((then, same), (other, not same)):
            if side is not None:
                self.read(side, how, (*jobs, (*name, is_it)))
                if _may_leave(side):
                    jobs = (*jobs, (*name, not is_it))
        return jobs

    def _is_queue(self, name):
        """
        Tell whether a condition only asks whether there is a queue at all.

        Parameters
        ----------
        name : str
            The condition.

        Returns
        -------
        bool
            Whether it is a variable that the function hands work to.
        """
        return name.isidentifier() and bool(re.search(rf"\b{name}\??\.(add|addBulk|send\w*|\w*rigger\w*)\(", self.code))

    def _job(self, asks):
        """
        Read a condition that asks for the name of the job.

        Parameters
        ----------
        asks : tree_sitter.Node
            The condition.

        Returns
        -------
        name : tuple of (str, bool) or None
            The name, as `Texts.read` gives it. None for any other condition.
        same : bool
            Whether the condition is met by that job, or by all others.
        """
        if asks.type == "binary_expression" and field(asks, "operator") in ("===", "==", "!==", "!="):
            if JOB_NAME.fullmatch(field(asks, "left")):
                return self.texts.read(asks.child_by_field_name("right")), field(asks, "operator")[0] == "="
        return None, False

    def _switch(self, node, how, jobs):
        """
        Read a ``switch``.

        Parameters
        ----------
        node : tree_sitter.Node
            The switch.
        how : str
            As in `read`.
        jobs : tuple
            As in `read`.

        Returns
        -------
        tuple or None
            As in `read`.
        """
        if JOB_NAME.fullmatch(text(unwrapped(node.child_by_field_name("value")))):
            names = []
            for case in node.child_by_field_name("body").named_children:
                if case.type != "switch_case":
                    continue
                names.append(self.texts.read(case.child_by_field_name("value")))
                code = case.children_by_field_name("body")
                for name in names if code else ():
                    left = (*jobs, (*name, True))
                    for part in code:
                        left = self.read(part, how, left) if left is not None else None
                names = [] if code else names
        return None if _may_leave(node, LEAVES - {"break_statement"}) else jobs

    def _try(self, node, how, jobs):
        """
        Read a ``try``.

        Parameters
        ----------
        node : tree_sitter.Node
            The try.
        how : str
            As in `read`.
        jobs : tuple
            As in `read`.

        Returns
        -------
        tuple or None
            As in `read`, for when nothing fails.
        """
        after = self.read(node.child_by_field_name("body"), how, jobs)
        rescue, last = node.child_by_field_name("handler"), node.child_by_field_name("finalizer")
        if rescue is not None:
            self.read(rescue.child_by_field_name("body"), "fails", jobs)
        if last is not None and self.read(last.child_by_field_name("body") or last, how, jobs) is None:
            return None
        return after

    def _is_held(self, call):
        """
        Tell whether a call that hands on work says when to stop or to wait, or may do so.

        Parameters
        ----------
        call : tree_sitter.Node
            The call.

        Returns
        -------
        bool
            Whether a count is in the work, its options have a delay or a name for it, or are made elsewhere. True also for a job
            whose name is only known when the code runs, unless it is the name of the job at hand.
        """
        handed, name = [unwrapped(node) for node in given(call)], dotted(called(call))
        if name.endswith((".send", ".sendEvent")):
            events = [node for node in _parts(handed[-1:]) if node.type == "object"]
            return any({"id", "ts"} & pairs(node).keys() or _counts(node) for node in events)
        first = 0
        if len(handed) > 1 and handed[0].type != "object" and not text(handed[0]).endswith(".data"):
            first = 1 if ".add" in name or name.startswith("tasks.") else 0
        if first and ".add" in name:
            said, sure = self.texts.read(handed[0])
            if not (sure or NAMES_IT.fullmatch(said) or JOB_NAME.fullmatch(said)):
                return True
        options = handed[first + 1 :]
        return _counts(*handed[: first + 1]) or any(node.type != "object" or _names(node) & {"...", *HOLDS} for node in options)


def _is_kept(call):
    """
    Tell whether a function waits for a call, or gives back what it gives.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether it does.
    """
    return is_awaited(call) or call.parent.type in ("return_statement", "arrow_function")


def _counts(*nodes):
    """
    Tell whether a count is in the work that is handed on.

    Parameters
    ----------
    *nodes : tree_sitter.Node
        The work.

    Returns
    -------
    bool
        Whether a name in it says so.
    """
    return any(COUNTS.fullmatch(name) for node in nodes for name in _names(node))


def _parts(nodes):
    """
    List some values, and those in the lists among them.

    Parameters
    ----------
    nodes : list of tree_sitter.Node
        The values.

    Returns
    -------
    list of tree_sitter.Node
        All of them.
    """
    return [part for node in nodes for part in (node.named_children if node.type == "array" else [node])]


def _names(node):
    """
    List the names in an object, also in the objects in it.

    Parameters
    ----------
    node : tree_sitter.Node
        The object, or any other value.

    Returns
    -------
    set of str
        The names, and ``...`` when it takes over what is in another object.
    """
    found, waiting = set(), [node]
    while waiting:
        node = waiting.pop()
        if node.type == "pair":
            found.add(field(node, "key"))
        elif node.type == "shorthand_property_identifier":
            found.add(text(node))
        elif node.type == "spread_element":
            found.add("...")
        waiting.extend(node.named_children)
    return found


def _may_leave(node, leaves=frozenset(LEAVES)):
    """
    Tell whether some code may lead past what follows it.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    leaves : set of str, optional
        What does so.

    Returns
    -------
    bool
        Whether it may.
    """
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type in leaves:
            return True
        if node.type not in FUNCTIONS:
            waiting.extend(node.named_children)
    return False
