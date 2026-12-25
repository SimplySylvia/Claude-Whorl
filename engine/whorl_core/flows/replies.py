"""Note, while a file is read, where a function answers a web request or gives up."""

import re
from http import HTTPStatus

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unwrapped
from ..facts.variables import FUNCTIONS

NOTED_AS = "replies"
"""What the clues are kept under, where a rule has its id."""

SENDS = re.compile(rb"\b[Rr]es(ponse|p)?\b|\breply\b|\bc(tx|ontext)?\.(json|text|html|body|redirect|notFound)\(|\bthrow\b")
"""What a file has in it that may answer."""

SENDERS = {"res", "resp", "response", "reply", "c", "ctx", "context", "Response", "NextResponse"}
"""What an answer is sent with, by its usual name."""

ANSWERS = re.compile(rb"""\b(GET|POST|PUT|PATCH|DELETE)\b|\bNextApiRe|['"](express|hono|@nestjs/common)['"/]""")
"""What a file has in it whose functions may hand the answering to others, as in ``return notFound()``."""

ERRORS = {
    "BadRequest": "400", "Unauthorized": "401", "Forbidden": "403", "NotFound": "404", "MethodNotAllowed": "405",
    "NotAcceptable": "406", "RequestTimeout": "408", "Conflict": "409", "Gone": "410", "PreconditionFailed": "412",
    "PayloadTooLarge": "413", "UnsupportedMediaType": "415", "UnprocessableEntity": "422", "InternalServerError": "500",
    "NotImplemented": "501", "BadGateway": "502", "ServiceUnavailable": "503", "GatewayTimeout": "504",
}  # fmt: skip
"""The web status of the errors that NestJS has, by their name without ``Exception``."""

WAYS = {"json", "send", "end", "text", "html", "body", "redirect", "sendStatus", "sendFile", "render", "notFound", "rewrite"}

GUARDS = {
    "if_statement", "else_clause", "switch_case", "switch_default", "catch_clause", "ternary_expression", "for_statement",
    "for_in_statement", "while_statement", "do_statement",
}  # fmt: skip
"""Code that may not run, so that a reply in it isn't the only one."""

LONGEST = 40
"""How much of a condition is told."""


def look(seen):
    """
    Find the replies in a file.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``does`` is ``reply``, ``redirect``, ``throw`` or ``ask``, for ``return other()``, with what it calls in ``call``.
        ``status`` is the web status when the code states it, and ``error`` what is thrown. ``when`` is there when it doesn't
        always run: the condition, ``catch``, or empty for anything else. ``rescue`` is for the calls in a ``catch``, with
        their lines.
    """
    if b"catch" in seen.root.text:
        yield from _rescues(seen)
    asks = ANSWERS.search(seen.root.text) is not None
    if not asks and not SENDS.search(seen.root.text):
        return
    names = {node.id: name for name, node in seen.functions}
    for function, listed in seen.calls.items():
        for _, call in listed:
            data = _thrown(call) or _sent(call)
            asked = asks and not data and _is_returned(call)
            if data or asked:
                what = dotted(called(call)) if asked else ""
                leads = [{"name": what}] if what.isidentifier() else []
                data = data or {"does": "ask", "status": "", "call": what}
                yield Clue(function, None, {**data, **_guard(call, names)}, [call.start_point.row + 1], leads)


def _rescues(seen):
    """
    Find what runs in a ``catch``.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each function that has a call there, with the lines of those calls.
    """
    for function, listed in seen.calls.items():
        lines = set()
        for _, call in listed:
            node = call.parent
            while node is not None and node.type not in FUNCTIONS and node.type != "catch_clause":
                node = node.parent
            if node is not None and node.type == "catch_clause":
                lines.add(call.start_point.row + 1)
        if lines:
            yield Clue(function, None, {"does": "rescue", "status": ""}, sorted(lines))


def _thrown(call):
    """
    Read ``throw new NotFoundException(…)``.

    Parameters
    ----------
    call : tree_sitter.Node
        A call.

    Returns
    -------
    dict or None
        The data of the clue, when the call makes what is thrown.
    """
    if call.parent.type != "throw_statement" or call.type != "new_expression":
        return None
    error, handed = dotted(called(call)).rpartition(".")[2], given(call)
    if error in ("Response", "NextResponse"):
        return {"does": "reply", "status": _status_in(handed[1:])}
    stated = [_number(part) for part in handed] if error == "HttpException" else []
    return {"does": "throw", "error": error, "status": ERRORS.get(error.removesuffix("Exception"), "") or "".join(stated)}


def _is_returned(call):
    """
    Tell whether a function returns what a call gives, as in ``return notFound()`` and ``() => notFound()``.

    Parameters
    ----------
    call : tree_sitter.Node
        A call.

    Returns
    -------
    bool
        Whether it does.
    """
    around = call.parent
    while around.type in ("await_expression", "parenthesized_expression"):
        around = around.parent
    return call.type == "call_expression" and around.type in ("return_statement", "arrow_function")


def _sent(call):
    """
    Read ``res.status(404).json(…)`` and the like.

    Parameters
    ----------
    call : tree_sitter.Node
        A call.

    Returns
    -------
    dict or None
        The data of the clue, when the call sends an answer.
    """
    handed, status = given(call), ""
    if call.type == "new_expression":
        if text(called(call)) not in ("Response", "NextResponse"):
            return None
        return {"does": "reply", "status": _status_in(handed[1:])}
    what = unwrapped(called(call))
    if what is None or what.type != "member_expression":
        return None
    way, owner = field(what, "property"), unwrapped(what.child_by_field_name("object"))
    while owner is not None and owner.type == "call_expression":  # res.status(404).json(…)
        inner = unwrapped(called(owner))
        if inner is None or inner.type != "member_expression":
            return None
        if field(inner, "property") in ("status", "code") and given(owner):
            status = _number(given(owner)[0])
        owner = unwrapped(inner.child_by_field_name("object"))
    if way not in WAYS or owner is None or text(owner) not in SENDERS:
        return None
    if way in ("json", "text") and not handed:
        return None  # await response.json() reads one
    if way == "sendStatus":
        status = _number(handed[0]) if handed else ""
    if way == "notFound":
        status = "404"
    return {"does": "redirect" if way == "redirect" else "reply", "status": status or _status_in(handed[1:])}


def _status_in(handed):
    """
    Find the status in what follows the answer, as in ``Response.json(body, { status: 404 })`` and ``c.json(body, 404)``.

    Parameters
    ----------
    handed : list of tree_sitter.Node
        The rest of what a call is given.

    Returns
    -------
    str
        The status, or nothing.
    """
    for part in handed:
        for pair in part.named_children if part.type == "object" else ():
            if pair.type == "pair" and field(pair, "key") == "status":
                return _number(pair.child_by_field_name("value"))
        if part.type == "number":
            return text(part)
    return ""


def _number(node):
    """
    Read a status.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    str
        The number, also for ``HttpStatus.NOT_FOUND``. Nothing when it is only known when the code runs.
    """
    node = unwrapped(node)
    if node.type == "member_expression" and dotted(node).rpartition(".")[0] in ("HttpStatus", "StatusCodes"):
        known = HTTPStatus.__members__.get(field(node, "property"))
        return str(known.value) if known else ""
    return text(node) if node.type == "number" else ""


def _guard(node, names):
    """
    Say when some code runs.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    names : dict of int to str
        Every function's full name in the file, by its node's id.

    Returns
    -------
    dict
        ``when``, as `look` says, or nothing when it always runs.
    """
    while node.parent is not None and node.id not in names and node.type not in FUNCTIONS:
        inside, node = node, node.parent
        if node.type not in GUARDS:
            continue
        if node.type == "catch_clause":
            return {"when": "catch"}
        condition = node.child_by_field_name("condition")
        if node.type == "if_statement" and inside != condition and inside == node.child_by_field_name("consequence"):
            words = " ".join(text(unwrapped(condition)).split())
            return {"when": words if len(words) <= LONGEST else words[: LONGEST - 1] + "…"}
        if inside != condition:
            return {"when": ""}
    return {}
