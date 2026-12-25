"""Which calls are slow: those that reach outside the program, and those that build something costly."""

import re

from ..facts.syntax import field, text, unwrapped

STORES = re.compile(r"(prisma|repository|repo|db|database|redis|knex|pool|mongo|mongoose|clickhouse|drizzle|kysely|trx|tx|dao)$", re.I)
"""Names of what gives access to a database or a cache."""

WEB = re.compile(r"^(fetch|axios|got|ky|superagent|\$fetch|ofetch)$")
"""Names that send a request."""

FILES = re.compile(r"^(fs|fsPromises|fsp|promises)$")
"""Names of the module that reads and writes files."""

ASKS = re.compile(
    r"^(find|m?get|hget|query|select|count|aggregate|group|exists|has|is|load|read|list|search|fetch|resolve|json|text|\$queryRaw|\$count)"
    r"(?![a-z])"
)
"""How the name of a method starts when it only asks for something."""

TELLS = re.compile(
    r"^(create|insert|update|upsert|delete|remove|save|[hm]?set|add|execute|exec|\$executeRaw|write|incr|decr|del|push|publish|send|expire)"
    r"(?![a-z])"
)
"""How the name of a method starts when it changes something."""

FILE_READS = re.compile(r"^(readFile|readdir|stat|lstat|access|realpath|exists)(Sync)?$")
"""Functions that read a file or a folder."""

FILE_WRITES = re.compile(r"^(writeFile|appendFile|mkdir|rm|rmdir|unlink|rename|copyFile|cp)(Sync)?$")
"""Functions that change one."""


def chain(call):
    """
    List the names that lead to a call, also through other calls.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    list of str
        For ``db.select().from(users)``, it is ``db``, ``select`` and ``from``. A start with no name is ``?``.
    """
    names, node = [], call
    while node is not None:
        node = unwrapped(node)
        if node.type in ("call_expression", "new_expression"):
            node = node.child_by_field_name("function") or node.child_by_field_name("constructor")
        elif node.type == "member_expression":
            names.append(field(node, "property"))
            node = node.child_by_field_name("object")
        elif node.type == "subscript_expression":
            node = node.child_by_field_name("object")
        else:
            names.append(text(node) if node.type in ("identifier", "this", "super") else "?")
            node = None
    return names[::-1]


def outside(call):
    """
    Say what a call reaches outside the program.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    str or None
        As in `outside_by_name`. A request that says its method isn't GET tells.
    """
    names = chain(call)
    if WEB.match(names[0]) and re.search(r"\bmethod:\s*(?!['\"`]get\b)", text(call), re.I):
        return "tells"
    return outside_by_name(names)


def outside_by_name(names):
    """
    Say what a call reaches outside the program, by what it is called.

    Parameters
    ----------
    names : list of str
        The names that lead to it, such as ``prisma``, ``user`` and ``findMany``.

    Returns
    -------
    str or None
        ``asks`` when it only gets something, ``tells`` when it changes something. None when it isn't known to reach outside.
    """
    first, last = names[0], names[-1]
    if WEB.match(first):
        return "tells" if last in ("post", "put", "patch", "delete") else "asks"
    if len(names) == 1 or FILES.match(names[-2]):
        if FILE_READS.match(last):
            return "asks"
        if FILE_WRITES.match(last):
            return "tells"
    at = next((number for number, name in enumerate(names[:-1]) if STORES.search(name)), None)
    if at is None:
        return None
    methods = names[at + 1 :]
    if any(TELLS.match(name) for name in methods):
        return "tells"
    return "asks" if any(ASKS.match(name) for name in methods) else None
