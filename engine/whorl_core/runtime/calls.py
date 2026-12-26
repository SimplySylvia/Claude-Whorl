"""Find the call in the code that a query, a request or a piece of work came from."""

import re

from ..data.queries import ASKS
from ..flows.effects import effect
from ..layout.contents import owners
from ..layout.words import call_label
from .clean import clean_name

NAMED_SPAN = re.compile(r"""(?:[sS]pan|[tT]raced?)\w*\(\s*(["'`])([^"'`$]+)\1""")
"""Where the code gives a span its name, as in ``tracer.startActiveSpan("price", …)``."""

WORDS = re.compile(r"[A-Za-z_]\w*")
"""The words of a line of code."""

VERBS = {
    "SELECT": re.compile(r"select|find|get|count|query|aggregate|groupBy|list|load|fetch|exists", re.I),
    "INSERT": re.compile(r"insert|create|add|save|upsert", re.I),
    "UPDATE": re.compile(r"update|set|save|upsert|increment", re.I),
    "DELETE": re.compile(r"delete|remove|destroy", re.I),
}  # fmt: skip
"""How the methods of a database client are called that send each kind of query."""

SENDS = re.compile(
    r"(^|\.)(fetch|\$fetch|axios|got|ky|request|undici)$|(axios|http|api|client)\w*\.(get|post|put|patch|delete|request)$", re.I
)
"""What sends a request to any address."""

DEEPEST = 4
"""How many calls down from a function the search goes."""

SURE = 15
"""How many letters of a query have to be the same for it to be that one."""

LONGEST_CALL = 10
"""How many lines of a call are read for what it asks."""


class Call:
    """
    A call that reaches out of the app.

    Parameters
    ----------
    owner : str
        The id of the function whose picture shows it.
    name : str
        What it calls, as it is written.
    how : str
        ``call``, ``new`` or ``jsx``.
    line : int
        Its line.
    package : str
        The package it leads to, or empty.
    text : str
        Its code.
    """

    def __init__(self, owner, name, how, line, package, text):
        self.owner, self.name, self.label, self.line = owner, name, call_label(name, how), line
        self.package, self.text = package, text


class Calls:
    """
    The calls of a repo, to look one up by what it did.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    sources : dict of str to dict
        The code of each file, as graph.json has it.
    """

    def __init__(self, db, sources):
        self.owners, self.out, self.down = owners(db), {}, {}
        self.names, self.spans = {}, {}
        nodes = db.execute("SELECT id, file, name, first_line, last_line FROM nodes").fetchall()
        files, in_file = {row[0]: row[1] for row in nodes}, {}
        for node, file, name, first, last in nodes:
            in_file.setdefault(file, []).append((last - first, first, last, node))
            for said in {name, re.split(r"[./]", name)[-1]}:
                self.names.setdefault(said, []).append((node, file))
        rows = db.execute("SELECT caller, name, how, await, line, leads, to_node, to_name FROM calls ORDER BY caller, number")
        for caller, name, how, waits, line, leads, to, to_name in rows:
            owner = self.owners[caller]
            if to:
                self.down.setdefault(owner, []).append(self.owners[to])
            elif effect(name, leads, waits) or ASKS.search(name):  # a query can be returned without waiting for it here
                lines = sources.get(files[caller], {}).get("lines", ())[line - 1 : line - 1 + LONGEST_CALL]
                package = to_name if leads == "package" else ""
                self.out.setdefault(owner, []).append(Call(owner, name, how, line, package, _one_call(lines)))
        for file, source in sources.items():
            for number, text in enumerate(source["lines"], 1):
                for found in NAMED_SPAN.finditer(text):
                    around = min((one for one in in_file.get(file, ()) if one[1] <= number <= one[2]), default=None)
                    if around:
                        self.spans.setdefault(clean_name(found[2]), set()).add(self.owners[around[3]])

    def function(self, name, file, near):
        """
        Find a function by the name a trace has for it.

        Parameters
        ----------
        name : str
            Its name, or the name the code gives to a span.
        file : str
            The file it is in, or empty when the trace doesn't say.
        near : collections.abc.Collection of str
            Functions that are known to belong to what called it.

        Returns
        -------
        str or None
            The id of the function whose picture shows it. None when none or several fit.
        """
        if len(spans := self.spans.get(name, ())) == 1:
            return next(iter(spans))
        for said in (name, name.rpartition(".")[2]):
            found = {self.owners[node] for node, there in self.names.get(said, ()) if file in ("", there)}
            if len(found) > 1:
                found &= set(near)
            if len(found) == 1:
                return found.pop()
        return None

    def functions(self):
        """
        List every function.

        Returns
        -------
        list of str
            The ids of those with a call that reaches out of the app.
        """
        return list(self.out)

    def reached(self, functions):
        """
        List the functions that some lead to, level by level.

        Parameters
        ----------
        functions : collections.abc.Iterable of str
            Where to start.

        Yields
        ------
        list of str
            The functions themselves, then what they call, and so on down to `DEEPEST`.
        """
        level, seen = list(dict.fromkeys(self.owners.get(one, one) for one in functions)), set()
        for _ in range(DEEPEST + 1):
            if not level:
                return
            seen.update(level)
            yield level
            level = list(dict.fromkeys(below for one in level for below in self.down.get(one, ()) if below not in seen))

    def find(self, functions, ways):
        """
        Find the one call below some functions that fits.

        Parameters
        ----------
        functions : collections.abc.Iterable of str
            Where to start.
        ways : list of collections.abc.Callable
            Tests that a call can pass, the surest one first.

        Returns
        -------
        Call or None
            The nearest one. None when none fits, or when several fit equally well: then nothing says which it was.
        """
        for level in self.reached(functions):
            calls = [call for one in level for call in self.out.get(one, ())]
            for fits in ways:
                if found := [call for call in calls if fits(call)]:
                    return found[0] if len(found) == 1 else None
        return None


def query_ways(thing):
    """
    Say how to tell the call that sent a query.

    Parameters
    ----------
    thing : things.Thing
        The query.

    Returns
    -------
    list of collections.abc.Callable
        Tests for `Calls.find`: its SQL is in the code, the client is called by the table's name, or by the command for a store
        without tables.
    """
    verb, _, table = thing.name.partition(" ")
    if not table:
        command = re.compile(rf"(redis|cache|kv|store)\w*\.{re.escape(verb)}$", re.I)
        return [lambda call: command.search(call.name)] if thing.how == "redis" else []
    table, does = _plain(table.rpartition(".")[2]), VERBS.get(verb.upper(), re.compile(""))
    sql = re.compile(rf"\b{re.escape(verb)}\b.*\b(?:FROM|INTO|UPDATE|JOIN)\s+[\"`\w.]*?\"?{re.escape(table)}s?\b", re.I | re.S)
    if verb.upper() == "UPDATE":
        sql = re.compile(rf"\bUPDATE\s+[\"`\w.]*?\"?{re.escape(table)}s?\b", re.I)
    asks = _shape(thing.detail)
    return [
        lambda call: len(asks) > SURE and asks == _shape(call.text),
        lambda call: len(asks) > SURE and asks in _shape(call.text),
        lambda call: sql.search(call.text),
        lambda call: table in map(_plain, call.name.split(".")[:-1]) and does.search(call.name.rpartition(".")[2]),
        lambda call: table in map(_plain, WORDS.findall(call.text.partition("(")[2])) and does.search(call.name.rpartition(".")[2]),
    ]


def request_ways(thing):
    """
    Say how to tell the call that sent a request to another service.

    Parameters
    ----------
    thing : things.Thing
        The request.

    Returns
    -------
    list of collections.abc.Callable
        Tests for `Calls.find`: the host is in the code, the call leads to a package named after it, or it is what sends requests.
    """
    parts = [part for part in thing.name.lower().split(".")[:-1] if len(part) > 3]
    return [
        lambda call: thing.name and thing.name in call.text,
        lambda call: any(part in call.package.lower() or part in call.name.lower().split(".") for part in parts),
        lambda call: SENDS.search(call.name),
    ]


def _one_call(lines):
    """
    Cut the code of one call out of the lines from where it begins.

    Parameters
    ----------
    lines : list of str
        The lines.

    Returns
    -------
    str
        The code up to the line where its brackets close.
    """
    depth, taken = 0, []
    for line in lines:
        taken.append(line)
        depth += line.count("(") - line.count(")")
        if depth <= 0:
            break
    return "\n".join(taken)


def _shape(text):
    """
    Reduce a query to what is the same in the code and in the trace.

    Parameters
    ----------
    text : str
        The query, or the code that has it.

    Returns
    -------
    str
        Its letters up to the first value, in lower case.
    """
    start = re.search(r"\b(select|insert|update|delete|with)\b", text, re.I)
    words = re.split(r"[?$'%:@]", text[start.start() :], maxsplit=1)[0] if start else ""
    return "".join(re.findall(r"[a-z0-9_*.,()=]", words.lower()))


def _plain(name):
    """
    Write a name so that a table and what stands for it in the code are the same.

    Parameters
    ----------
    name : str
        Such as ``OrderItems``, ``order_item`` or ``orderItem``.

    Returns
    -------
    str
        In lower case, without underscores and without the plural's ``s``.
    """
    return name.replace("_", "").lower().removesuffix("s")
