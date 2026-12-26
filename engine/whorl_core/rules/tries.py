"""Note how many times code tries again, and which calls keep an error to themselves, so that a rule can multiply the tries."""

import re

from ..entries.sends import objects
from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, is_awaited, text, unwrapped
from ..facts.variables import FUNCTIONS, within
from .limits import find, function_around, tests_of

MAY_RETRY = re.compile(rb"retr(y|ies)|attempt|backoff|tries|queue", re.I)
"""What stands in a file that tries again. The others only have their quiet calls noted."""

HELPERS = re.compile(r"retr(y|ies)|backoff|attempt$", re.I)
"""What a function is called that tries what it is handed."""

OPTIONS = {
    "retries": 1, "maxRetries": 1, "retryCount": 1,
    "maxAttempts": 0, "attempts": 0, "numOfAttempts": 0, "maxTries": 0, "tries": 0, "times": 0,
}  # fmt: skip
"""Options that say how often something is tried, with 1 for those that don't count the first time."""

COUNTER = re.compile(r"^(i|n)$|attempt|retr(y|ies)|tries|count", re.I)
"""What a variable is called that counts the tries."""

FLIPPED = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "===": "===", "==": "=="}
"""Each comparison, read from the other side."""

THROWS = {"throw_statement"}
"""What passes an error on."""

SMALL = re.compile(r"(console|log|logger|Math|JSON|Object|Date|Array|String|Number|set[A-Z]\w*)\b")
"""How calls start whose errors don't matter here."""


def look_at_tries(seen, texts, retries):
    """
    Note everything about trying again in a file.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    texts : entries.texts.Texts
        Reads the names in it.
    retries : list of facts.seen.Clue
        The loops with a ``try`` in them, from `retries.look`.

    Yields
    ------
    facts.seen.Clue
        ``loop``: how often it tries, which calls it tries, and whether it tries what the function is handed. ``helper``: a
        call that is handed what to try. ``queue`` and ``job``: how often a queue tries its jobs, or this one. Without
        ``times``, the name that comes along leads to a ``policy``, an object that says it. ``quiet``: the calls of a
        function whose errors go no further.
    """
    if b"catch" in seen.root.text or b"void " in seen.root.text:
        yield from _quiet(seen)
    if not MAY_RETRY.search(seen.root.text):
        return
    yield from _policies(seen)
    loops = {(function, number): loop for function, number, loop in seen.loops}
    for clue in retries:
        loop = loops[clue.function, clue.loop]
        around = function_around(loop)
        takes = _parameters(around)
        inside = [(at, call) for at, call in seen.calls.get(clue.function, ()) if within(call, loop)]
        tries = find(loop.child_by_field_name("body"), {"try_statement"})
        tried = next(node for node in tries if node.child_by_field_name("handler") is not None)
        body, bodies = tried.child_by_field_name("body"), [part.child_by_field_name("body") for part in (around, loop)]
        does = [(at, call) for at, call in inside if within(call, body)]
        yield Clue(clue.function, clue.loop, {
            "is": "loop", **_times_of(loop, seen, takes), "calls": [at for at, _ in does],
            "handed": any(dotted(called(call)).partition(".")[0] in takes for _, call in does),
            "only": _only(tried.child_by_field_name("handler")) if clue.data["picky"] else [],
            "throws": any(find(part, THROWS) for part in bodies if part is not None),
        }, [loop.start_point.row + 1])
    for function, listed in seen.calls.items():
        for number, call in listed:
            yield from _look_at_call(seen, texts, function, number, call)


def _only(catch):
    """
    List what a ``catch`` asks about the error, when it only tries again after one kind.

    Parameters
    ----------
    catch : tree_sitter.Node
        The ``catch``.

    Returns
    -------
    list of str
        The functions and the classes in its conditions, such as ``isDeadlock``.
    """
    found = set()
    for branch in find(catch.child_by_field_name("body"), {"if_statement"}):
        for part in find(branch.child_by_field_name("condition"), {"call_expression", "binary_expression"}):
            if part.type == "call_expression":
                found.add(dotted(called(part)))
            elif field(part, "operator") == "instanceof":
                found.add(field(part, "right"))
    return sorted(found)


def _look_at_call(seen, texts, function, number, call):
    """
    Note a call when it says how often something is tried.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    texts : entries.texts.Texts
        Reads the names in it.
    function : str
        The function it is in.
    number : int
        Its number there.
    call : tree_sitter.Node
        The call.

    Yields
    ------
    facts.seen.Clue
        A ``helper``, a ``queue`` or a ``job``, as `look_at_tries` says.
    """
    name = dotted(called(call)) if called(call) is not None else ""
    handed, line = [*map(unwrapped, given(call))], [call.start_point.row + 1]
    last = name.rpartition(".")[2]
    if last in ("Queue", "Bull") and handed:
        times, says = _first(handed[1:], seen, "defaultJobOptions")
        if times or says:
            data = {"is": "queue", "name": texts.read(handed[0]), "times": times}
            yield Clue(function, None, data, line, [{"name": says}] if says else [])
    elif last in ("add", "addBulk"):
        times, says = _first(handed[1:] if last == "add" else objects(handed), seen)
        if times or says:
            data = {"is": "job", "call": name, "times": times}
            yield Clue(function, None, data, line, [{"name": says}] if says else [])
    elif HELPERS.search(last) and any(node.type in FUNCTIONS or node.type == "identifier" for node in handed):
        said = {}
        for at, node in enumerate(handed):
            if node.type == "object":
                said.update(_numbers(node, seen))
            elif (value := _number(node, seen)) is not None:
                said[str(at)] = value
        yield Clue(function, None, {"is": "helper", "number": number, "said": said}, line)


def _quiet(seen):
    """
    Note the calls whose errors stay where they are.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``quiet``, with their numbers, for each function that has some: those in a ``try`` whose ``catch`` never throws, those
        with a ``.catch()``, and those that nothing waits for.
    """
    for function, listed in seen.calls.items():
        named = [(number, call, dotted(called(call)) if called(call) is not None else "") for number, call in listed]
        numbers = [number for number, call, name in named if not SMALL.match(name) and _is_quiet(call)]
        if numbers:
            yield Clue(function, None, {"is": "quiet", "calls": numbers})


def _is_quiet(call):
    """
    Tell whether an error of a call goes no further than its function.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether something takes it.
    """
    node, parent = call, call.parent
    if parent.type == "unary_expression" and text(parent).startswith("void"):
        return True
    while parent is not None and node.type not in FUNCTIONS:
        is_object = parent.type == "member_expression" and parent.child_by_field_name("object") == node
        if is_object and field(parent, "property") == "catch":
            handed = given(parent.parent) if parent.parent.type == "call_expression" else []
            return not (handed and "throw" in text(handed[0]))
        if parent.type == "try_statement" and parent.child_by_field_name("body") == node:
            catch = parent.child_by_field_name("handler")
            if catch is not None and not find(catch, THROWS) and "reject" not in text(catch):
                return True
        node, parent = parent, parent.parent
    return False


def _parameters(function):
    """
    List what a function takes.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Returns
    -------
    dict of str to tuple of (int, str or None)
        For each name its place, and the option it is when the parameter is taken apart: ``{ retries = 3 }``.
    """
    names, takes = {}, function.child_by_field_name("parameters")
    for at, part in enumerate(takes.named_children if takes is not None else ()):
        pattern = part.child_by_field_name("pattern") or part
        if pattern.type == "identifier":
            names[text(pattern)] = (at, None)
        elif pattern.type == "object_pattern":
            for item in pattern.named_children:
                if item.type == "shorthand_property_identifier_pattern":
                    names[text(item)] = (at, text(item))
                elif item.type == "object_assignment_pattern":
                    names[field(item, "left")] = (at, field(item, "left"))
    return names


def _times_of(loop, seen, takes):
    """
    Read how many times a loop tries.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    seen : facts.seen.Seen
        The file.
    takes : dict
        What its function takes, from `_parameters`.

    Returns
    -------
    dict
        ``times``, when the file says it. With ``said_by``, the option or the place of a parameter that says it to each call, and
        ``more``, what to add to that. Empty when it can't be read.
    """
    head = loop.child_by_field_name("condition")
    for condition in tests_of(loop):
        for test in [condition, *find(condition, {"binary_expression"})]:
            test = unwrapped(test)
            if test.type != "binary_expression" or field(test, "operator") not in FLIPPED:
                continue
            sign = field(test, "operator")
            left, right = (unwrapped(test.child_by_field_name(side)) for side in ("left", "right"))
            if not COUNTER.search(text(left)) or left.type not in ("identifier", "update_expression"):
                left, sign, right = right, FLIPPED[sign], left
            if left.type not in ("identifier", "update_expression") or not COUNTER.search(text(left)):
                continue
            more = _more(text(left).strip("+-"), sign, test, loop, within(test, head) if head is not None else False)
            limit, extra = _split(right)
            found = {} if (value := _number(limit, seen)) is None else {"times": value + more + extra}
            if text(limit) in takes:
                at, option = takes[text(limit)]
                found.update(said_by=option or str(at), more=more + extra)
            if found:
                return found
    return {}


def _more(name, sign, test, loop, is_head):
    """
    Work out how a limit and the number of tries differ.

    Parameters
    ----------
    name : str
        The variable that counts.
    sign : str
        How it is compared with the limit.
    test : tree_sitter.Node
        The comparison.
    loop : tree_sitter.Node
        The loop.
    is_head : bool
        Whether the loop goes on while it is true. Else the loop ends when it is.

    Returns
    -------
    int
        What to add to the limit: 1 for ``i <= limit`` from 0, 0 for ``i < limit``.
    """
    first = re.search(rf"\b{re.escape(name)}\b[^=;,()]*=\s*(\d+)", text(function_around(loop)))
    start = int(first[1]) if first else 0
    if is_head:
        return (sign == "<=") - start
    counted = re.search(rf"\b{re.escape(name)}\s*(\+\+|\+=)|\+\+{re.escape(name)}\b", text(loop.child_by_field_name("body")))
    before = counted is not None and loop.child_by_field_name("body").start_byte + counted.start() <= test.end_byte
    return (sign == ">") + (not before) - start


def _split(node):
    """
    Take a small number off a limit.

    Parameters
    ----------
    node : tree_sitter.Node
        Such as ``limit - 1``.

    Returns
    -------
    limit : tree_sitter.Node
        The rest.
    extra : int
        The number, below 0 when it is taken off.
    """
    if node.type == "binary_expression" and field(node, "operator") in ("+", "-") and field(node, "right").isdigit():
        return unwrapped(node.child_by_field_name("left")), int(field(node, "operator") + field(node, "right"))
    return node, 0


def _number(node, seen):
    """
    Read a number.

    Parameters
    ----------
    node : tree_sitter.Node
        A number, or a name or an option that has one.
    seen : facts.seen.Seen
        The file.

    Returns
    -------
    int or None
        None when the file doesn't say it, or says several.
    """
    node = unwrapped(node)
    if node.type == "number":
        return int(text(node)) if text(node).isdigit() else None
    if node.type == "binary_expression" and field(node, "operator") in ("??", "||"):
        return _number(node.child_by_field_name("right"), seen)
    name = field(node, "property") if node.type == "member_expression" and text(node).startswith("this.") else text(node)
    if node.type not in ("identifier", "member_expression") or not re.fullmatch(r"[\w$]+", name):
        return None
    typed, other = r"(?::\s*number\s*)?", r"(?:[\w.?]+\s*(?:\?\?|\|\|)\s*)?"
    found = re.findall(rf"\b{re.escape(name)}\b\s*{typed}=\s*{other}(\d+)\s*[;,)}}\n]", text(seen.root))
    return int(found[0]) if len(set(found)) == 1 else None


def _numbers(node, seen):
    """
    Read the options of an object that are numbers.

    Parameters
    ----------
    node : tree_sitter.Node
        The object.
    seen : facts.seen.Seen
        The file.

    Returns
    -------
    dict of str to int or None
        By name. None for one that says how often to try, and that can't be read.
    """
    found = {}
    for part in node.named_children:
        name = field(part, "key") if part.type == "pair" else text(part) if part.type == "shorthand_property_identifier" else None
        if name in OPTIONS:
            found[name] = _number(part.child_by_field_name("value") if part.type == "pair" else part, seen)
    return found


def _options(node, seen, inside=None):
    """
    Read how often a queue tries, from its options.

    Parameters
    ----------
    node : tree_sitter.Node
        What stands where the options do.
    seen : facts.seen.Seen
        The file.
    inside : str, optional
        The option that holds those of a job.

    Returns
    -------
    times : int or None
        The number of ``attempts``.
    name : str or None
        Without it, the name of the object that may say it, as in ``{ ...JOB_OPTIONS }``.
    """
    if node.type != "object":
        return None, text(node) if node.type == "identifier" and not inside else None
    pairs = [part for part in node.named_children if part.type == "pair"]
    parts = {field(part, "key"): unwrapped(part.child_by_field_name("value")) for part in pairs}
    for key in (inside,) if inside else ("opts",):
        if key in parts:
            return _options(parts[key], seen)
    if inside:
        return None, None
    if "attempts" in parts:
        return _number(parts["attempts"], seen), None
    spread = [part.named_children[0] for part in node.named_children if part.type == "spread_element"]
    return None, next((text(part) for part in spread if part.type == "identifier"), None)


def _first(nodes, seen, inside=None):
    """
    Read how often a queue tries, from the first of some nodes that says it.

    Parameters
    ----------
    nodes : iterable of tree_sitter.Node
        What a call is given.
    seen : facts.seen.Seen
        The file.
    inside : str, optional
        The option that holds those of a job.

    Returns
    -------
    tuple of (int or None, str or None)
        As `_options` gives it.
    """
    return next((found for node in nodes if any(found := _options(node, seen, inside))), (None, None))


def _policies(seen):
    """
    Note the objects at the top of a file that say how often to try a job.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.

    Yields
    ------
    facts.seen.Clue
        ``policy``, with its ``name`` and the ``times``.
    """
    for part in seen.root.named_children:
        part = part.child_by_field_name("declaration") or part if part.type == "export_statement" else part
        for item in part.named_children if part.type == "lexical_declaration" else ():
            value = item.child_by_field_name("value") if item.type == "variable_declarator" else None
            value = value and unwrapped(value)
            if value and value.type == "object" and (times := _options(value, seen)[0]):
                data = {"is": "policy", "name": field(item, "name"), "times": times}
                yield Clue("<file>", None, data, [item.start_point.row + 1])
