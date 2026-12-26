"""Note, while a Python file is read, where a function answers a web request or gives up."""

import re
from http import HTTPStatus

from ..entries.python.values import given
from ..facts.python.syntax import dotted
from ..facts.seen import Clue
from ..facts.syntax import text
from .replies import LONGEST

ANSWERS = re.compile(r"\w*Response(Redirect|PermanentRedirect|NotFound|BadRequest|Forbidden|NotAllowed|Gone|ServerError)?")
"""What an answer is called in FastAPI, Django, Django REST framework and Flask."""

BY_NAME = {"BadRequest": "400", "Forbidden": "403", "NotFound": "404", "NotAllowed": "405", "Gone": "410", "ServerError": "500"}
"""The web status that the end of an answer's name in Django stands for."""

WAYS = {"jsonify", "render", "render_template", "make_response", "send_file", "send_from_directory"}
"""The functions that make an answer."""

REDIRECTS = {"redirect", "RedirectResponse", "HttpResponseRedirect", "HttpResponsePermanentRedirect"}

ERRORS = {
    "Http404": "404", "NotFound": "404", "PermissionDenied": "403", "Forbidden": "403", "NotAuthenticated": "401",
    "AuthenticationFailed": "401", "Unauthorized": "401", "BadRequest": "400", "ParseError": "400", "MethodNotAllowed": "405",
    "Conflict": "409", "Gone": "410", "Throttled": "429", "TooManyRequests": "429",
}  # fmt: skip
"""The web status of the errors that Django, Django REST framework and Flask answer by themselves."""

NAMED = re.compile(r"HTTP_(\d{3})_\w+")
"""A status by its name in FastAPI and Django REST framework."""

GUARDS = {
    "if_statement", "elif_clause", "else_clause", "case_clause", "except_clause", "conditional_expression", "for_statement",
    "while_statement",
}  # fmt: skip
"""Code that may not run, so that a reply in it isn't the only one."""

FUNCTIONS = ("function_definition", "lambda")


def look(seen):
    """
    Find the replies in a Python file.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``reply``, ``redirect``, ``throw`` and ``rescue``, as `replies.look` says.
    """
    for function, listed in seen.calls.items():
        rescued = set()
        for _, call in listed:
            line, guard = call.start_point.row + 1, _guard(call)
            if guard.pop("rescued", False):
                rescued.add(line)
            if data := _raised(call) or _returned(call):
                yield Clue(function, None, {**data, **guard}, [line])
        if rescued:
            yield Clue(function, None, {"does": "rescue", "status": ""}, sorted(rescued))


def _raised(call):
    """
    Read ``raise HTTPException(404)`` and ``abort(404)``.

    Parameters
    ----------
    call : tree_sitter.Node
        A call.

    Returns
    -------
    dict or None
        The data of the clue.
    """
    name, (placed, named) = dotted(call.child_by_field_name("function")).rpartition(".")[2], given(call)
    if call.parent.type == "raise_statement" and call.parent.named_children[0] == call:
        stated = named.get("status_code") or named.get("code") or (placed[0] if placed and name == "HTTPException" else None)
        return {"does": "throw", "error": name, "status": _number(stated) or ERRORS.get(name, "")}
    if name == "abort" and placed and _number(placed[0]):
        return {"does": "throw", "error": name, "status": _number(placed[0])}
    return None


def _returned(call):
    """
    Read ``return JSONResponse(…, status_code=404)`` and the like.

    Parameters
    ----------
    call : tree_sitter.Node
        A call.

    Returns
    -------
    dict or None
        The data of the clue, when the function returns the answer that the call makes.
    """
    around, after = call.parent, ""
    if around.type == "expression_list":  # return jsonify(error=…), 404
        parts = around.named_children  # only one in `return answer(),`
        after = _number(parts[1]) if parts[0] == call and len(parts) > 1 else ""
        around = around.parent
    name = dotted(call.child_by_field_name("function")).rpartition(".")[2]
    if around.type != "return_statement":
        return None
    if name in REDIRECTS:
        return {"does": "redirect", "status": ""}
    answer = ANSWERS.fullmatch(name)
    if answer is None and name not in WAYS:
        return None
    _, named = given(call)
    stated = _number(named.get("status_code") or named.get("status"))
    return {"does": "reply", "status": after or stated or BY_NAME.get(answer[1] if answer else "", "")}


def _number(node):
    """
    Read a status.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The value.

    Returns
    -------
    str
        The number, also for ``status.HTTP_404_NOT_FOUND`` and ``HTTPStatus.NOT_FOUND``. Nothing when only the code's run can tell.
    """
    if node is None:
        return ""
    if node.type == "integer":
        return text(node)
    holder, _, name = dotted(node).removesuffix(".value").rpartition(".")
    if found := NAMED.fullmatch(name):
        return found[1]
    known = HTTPStatus.__members__.get(name) if holder.endswith("HTTPStatus") else None
    return str(known.value) if known else ""


def _guard(node):
    """
    Say when some code runs.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    dict
        ``when``, as `replies.look` says, or nothing when it always runs. ``rescued`` when an ``except`` is around it.
    """
    found = {}
    while node.parent is not None and node.parent.type not in FUNCTIONS:
        inside, node = node, node.parent
        if node.type == "except_clause":
            return {"when": found.get("when") or "catch", "rescued": True}
        if node.type not in GUARDS or "when" in found:
            continue
        condition = node.child_by_field_name("condition")
        if condition is not None and inside == node.child_by_field_name("consequence"):
            words = " ".join(text(condition).split())
            found["when"] = words if len(words) <= LONGEST else words[: LONGEST - 1] + "…"
        elif condition is None or inside != condition:
            found["when"] = ""
    return found
