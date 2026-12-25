"""Which calls are slow: those that reach outside the program, and those that build something costly."""

import re

from ..facts.syntax import field, text, unwrapped
from ..facts.variables import FUNCTIONS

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

WRITING_SQL = re.compile(r"[`'\"]\s*(insert|update|delete|merge|with\b.*\b(insert into|update|delete from))\b", re.I | re.S)
"""How SQL starts that changes something."""

KEEPS = re.compile(r"cache|memo", re.I)
"""Names of what keeps an answer for next time."""

DEEPEST = 4
"""How many functions of the repo a call is followed through."""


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
        As in `outside_by_name`. A request that says its method isn't GET tells, and so does SQL that writes.
    """
    names = chain(call)
    if WEB.match(names[0]) and re.search(r"\bmethod:\s*(?!['\"`]get\b)", text(call), re.I):
        return "tells"
    what = outside_by_name(names)
    return "tells" if what == "asks" and _writes(call) else what


def _writes(call):
    """
    Tell whether a call sends SQL that changes something.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether its first argument is such SQL, or a name that the same function gives such SQL.
    """
    given = call.child_by_field_name("arguments")
    if given is None or not given.named_children:
        return False
    sql = unwrapped(given if given.type == "template_string" else given.named_children[0])
    if sql is not None and sql.type == "identifier":
        around = call
        while around.parent is not None and around.type not in FUNCTIONS:
            around = around.parent
        made = re.search(rf"\b{re.escape(text(sql))}\s*=\s*([`'\"][^`'\"]*)", text(around))
        return made is not None and WRITING_SQL.match(made[1]) is not None
    return sql is not None and WRITING_SQL.match(text(sql)) is not None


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


def asks_through(db, node, deepest=DEEPEST):
    """
    Follow a function to where it asks for something outside the program.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.
    deepest : int, optional
        How many functions to follow.

    Returns
    -------
    list of str
        The calls on the way, each with its file and line. Empty when it doesn't get there, may keep the answer, or changes
        something on the way.
    """
    calls = db.execute(
        "SELECT c.name, c.line, c.to_node, n.file FROM calls c JOIN nodes n ON n.id = c.caller"
        " WHERE c.caller = ? ORDER BY c.number",
        (node,),
    ).fetchall()
    if any(KEEPS.search(name) for name, *_ in calls) or not calls:
        return []
    found = [outside_by_name(name.split(".")) for name, *_ in calls]
    if "tells" in found:
        return []
    if "asks" in found:
        name, line, _, file = calls[found.index("asks")]
        return [f"{name} ({file}:{line})"]
    for name, line, target, file in calls:
        if deepest > 1 and target and target != node and (way := asks_through(db, target, deepest - 1)):
            return [f"{name} ({file}:{line})", *way]
    return []
