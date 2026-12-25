"""Where code hands work to a queue, or tells of an event that starts some."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unwrapped
from .nest import pairs

ADDS = ("add", "addBulk")
"""What hands jobs to a queue of Bull or BullMQ."""

TRIGGERS = re.compile(r"(batchT|t)rigger(AndWait|AndSubscribe|AndPoll)?")
"""What starts a task of Trigger.dev."""

INNGEST = re.compile(r"(^|\.)\w*inngest\w*\.send$|\.sendEvent$", re.I)
"""What tells Inngest of events."""


def look_at_sends(seen, texts):
    """
    Note the calls that hand out work.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    texts : texts.Texts
        Reads the names in it.

    Yields
    ------
    facts.seen.Clue
        ``send``: the ``call`` hands work to a queue or a task, or tells of an event. ``to`` is its name, as `Texts.read` gives it.
        Without it, the one name that comes along leads to the variable that holds the queue, or to the function that gives it.
        ``job`` is the job's name in the same way, or None when it has none.
    """
    for function, listed in seen.calls.items():
        for _, call in listed:
            to = called(call)
            if call.type != "call_expression" or to is None or to.type != "member_expression":
                continue
            last, name, handed, lines = field(to, "property"), dotted(to), given(call), [call.start_point.row + 1]
            if INNGEST.search(name):
                for event in _events(handed):
                    yield Clue(function, None, {"is": "send", "call": name, "to": texts.read(event), "job": None}, lines)
            elif name in ("tasks.trigger", "tasks.batchTrigger", "tasks.triggerAndWait") and handed:
                yield Clue(function, None, {"is": "send", "call": name, "to": texts.read(handed[0]), "job": None}, lines)
            elif last in ADDS or TRIGGERS.fullmatch(last):
                named, holder = _queue(to.child_by_field_name("object"))
                if named is None and holder is None:
                    continue
                job = _job(last, handed) if last in ADDS else None
                data = {"is": "send", "call": name, "job": job and texts.read(job)}
                if named is not None:
                    yield Clue(function, None, {**data, "to": texts.read(named)}, lines)
                else:
                    yield Clue(function, None, data, lines, [{"name": holder}])


def _job(last, handed):
    """
    Find the name of the job that a queue is given.

    Parameters
    ----------
    last : str
        ``add`` or ``addBulk``.
    handed : list of tree_sitter.Node
        What the call is given.

    Returns
    -------
    tree_sitter.Node or None
        Where it stands. None for ``add(data)``, a job without a name. For several jobs with different names, or a list that is made
        elsewhere, the list.
    """
    if last == "addBulk":
        names = {text(name): name for made in _objects(handed[:1]) if (name := pairs(made).get("name")) is not None}
        return next(iter(names.values())) if len(names) == 1 else handed[0] if handed else None
    first = unwrapped(handed[0]) if handed else None
    return None if first is None or first.type == "object" else first


def _objects(nodes):
    """
    List the objects in what a call is given, also those in a list and those that ``items.map((item) => ({ … }))`` makes.

    Parameters
    ----------
    nodes : list of tree_sitter.Node
        What it is given.

    Yields
    ------
    tree_sitter.Node
        Each object.
    """
    for node in map(unwrapped, nodes):
        if node.type == "object":
            yield node
        elif node.type == "array":
            yield from _objects([part for part in node.named_children if part.type != "comment"])
        elif node.type == "call_expression" and dotted(called(node)).endswith(".map") and given(node):
            made = given(node)[0].child_by_field_name("body")
            if made is not None:
                yield from _objects([made] if made.type != "statement_block" else [])


def _events(handed):
    """
    Find the names of the events that Inngest is told of.

    Parameters
    ----------
    handed : list of tree_sitter.Node
        What the call is given.

    Returns
    -------
    list of tree_sitter.Node
        Where each stands.
    """
    names = [pairs(made).get("name") for made in _objects(handed)]
    return [name for name in names if name is not None]


def _queue(node):
    """
    Find out which queue a value is.

    Parameters
    ----------
    node : tree_sitter.Node
        What ``add`` or ``trigger`` is called on.

    Returns
    -------
    named : tree_sitter.Node or None
        Where the queue's name stands, when the file has the place that makes or asks for the queue.
    holder : str or None
        Else the name to follow to it. None for both when it isn't a queue.
    """
    node = unwrapped(node)
    if node.type == "identifier":
        made = local(node)
        if made is None or (unwrapped(made).type == "call_expression" and dotted(called(unwrapped(made))).lower().endswith("task")):
            return None, text(node)  # a task of Trigger.dev is known by its variable, also in its own file
        return _made(made)
    if node.type == "member_expression" and node.child_by_field_name("object").type == "this":
        return _field(node)
    return _made(node)


def _made(node):
    """
    Read the code that gives a queue.

    Parameters
    ----------
    node : tree_sitter.Node
        Such as ``new Queue("mails")`` or ``MailQueue.getInstance()``.

    Returns
    -------
    tuple of (tree_sitter.Node or None, str or None)
        As `_queue` gives them.
    """
    node = unwrapped(node)
    if node.type == "await_expression":
        node = unwrapped(node.named_children[0])
    if node.type == "new_expression":
        return (given(node)[0], None) if dotted(called(node)) in ("Queue", "Bull") and given(node) else (None, None)
    name = dotted(called(node)) if node.type == "call_expression" else dotted(node)
    return (None, None) if "?" in name else (None, name)


def local(node):
    """
    Find what a variable is made of, when it is made in a function around a place or at the top of the file.

    Parameters
    ----------
    node : tree_sitter.Node
        A place with its name.

    Returns
    -------
    tree_sitter.Node or None
        The code. None when it gets its value in another way.
    """
    name, around = text(node), node.parent
    while around is not None:
        if around.type in ("statement_block", "program"):
            for part in around.named_children:
                part = part.child_by_field_name("declaration") or part if part.type == "export_statement" else part
                for item in part.named_children if part.type == "lexical_declaration" else ():
                    if item.type == "variable_declarator" and field(item, "name") == name:
                        return item.child_by_field_name("value")
        around = around.parent
    return None


def _field(node):
    """
    Find the queue that a class keeps in one of its fields.

    Parameters
    ----------
    node : tree_sitter.Node
        The field, such as ``this.mails``.

    Returns
    -------
    tuple of (tree_sitter.Node or None, str or None)
        As `_queue` gives them. NestJS puts a queue there that ``@InjectQueue("mails")`` asks for.
    """
    name, body = field(node, "property"), node.parent
    while body is not None and body.type != "class_body":
        body = body.parent
    for member in body.named_children if body is not None else ():
        if member.type == "public_field_definition" and field(member, "name") == name:
            asks = _injected(member)
            value = member.child_by_field_name("value")
            return (asks, None) if asks is not None else _made(value) if value is not None else (None, None)
        if member.type == "method_definition" and field(member, "name") == "constructor":
            for part in member.child_by_field_name("parameters").named_children:
                if field(part, "pattern") == name:
                    return _injected(part), None
    return None, None


def _injected(node):
    """
    Read ``@InjectQueue(…)``.

    Parameters
    ----------
    node : tree_sitter.Node
        The parameter or the field below it.

    Returns
    -------
    tree_sitter.Node or None
        Where the queue's name stands.
    """
    for part in node.named_children:
        if part.type == "decorator" and part.named_children[0].type == "call_expression":
            call = part.named_children[0]
            if dotted(called(call)) == "InjectQueue" and given(call):
                return given(call)[0]
    return None
