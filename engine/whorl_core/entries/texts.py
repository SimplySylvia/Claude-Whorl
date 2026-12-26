"""Which text the code means where the name of a queue, a job or an event stands."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unquoted, unwrapped

ABOUT = re.compile(r"queue|job|event|task|topic|process|worker|cron|schedule|channel|url|base|api|path|host|endpoint", re.I)
"""What a constant is called that other files may name a queue, a job or an address with, so that not every constant has to be kept."""

NAMES_IT = re.compile(r"[A-Z]\w*(\.\w+)*")
"""How code is written that stands for the same text wherever it is, such as ``QueueName.Mail``."""

LONGEST = 80
"""How much of the code is told that stands where a name or a schedule should."""


class Texts:
    """
    The names of queues, jobs and events in one file.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    """

    def __init__(self, seen):
        self.seen = seen
        self.functions = {node.id: name for name, node in seen.functions}
        self.constants = {}
        for name, says, line in _constants(seen.root):
            self.constants.setdefault(name, (says, line))
        self.asked = {}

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
        return self.read(node)[0]

    def read(self, node):
        """
        Read a name, and tell whether it is a text.

        Parameters
        ----------
        node : tree_sitter.Node
            The value.

        Returns
        -------
        said : str
            As `said` gives it.
        sure : bool
            Whether that is the text itself. Another file may still say what the code stands for: `Meanings` finds out.
        """
        node = unwrapped(node)
        if node.type == "string":
            return unquoted(node), True
        code = " ".join(text(node).split())[:LONGEST]
        if node.type not in ("identifier", "member_expression"):
            return code, False
        name, _, member = dotted(node).partition(".")
        says = self.constants.get(name, (None,))[0]
        says = says.get(member) if isinstance(says, dict) else None if member else says
        if says is not None:
            return says, True
        if name not in ("?", "this") and "?" not in member:
            self.asked.setdefault(code, node)
        return code, False

    def clues(self):
        """
        Note what other files need to know, and what this one needs from them.

        Yields
        ------
        facts.seen.Clue
            ``constant``: the ``name`` at the top of the file ``says`` a text, or several by the names in it. ``mention``: some
            ``code`` stood where the name of a queue, a job or an event should, and only another file can say what it is.
        """
        for name, (says, line) in self.constants.items():
            if ABOUT.search(name) or isinstance(says, dict) and any(map(ABOUT.search, says)):
                yield Clue("<file>", None, {"is": "constant", "name": name, "says": says}, [line])
        for code, node in self.asked.items():
            yield Clue(self._around(node), None, {"is": "mention", "code": code}, [node.start_point.row + 1], [{"name": dotted(node)}])

    def _around(self, node):
        """
        Find the function some code is in.

        Parameters
        ----------
        node : tree_sitter.Node
            The code.

        Returns
        -------
        str
            Its full name.
        """
        while node is not None and node.id not in self.functions:
            node = node.parent
        return "<file>" if node is None else self.functions[node.id]


class Meanings:
    """
    What the names of queues, jobs and events in all files stand for.

    Parameters
    ----------
    noted : dict of str to list of rules.clues.Kept
        What `Texts.clues` noted in every file, by what it is.
    """

    def __init__(self, noted):
        says = {(clue.file, clue.data["name"]): clue.data["says"] for clue in noted.get("constant", ())}
        self.known, self.asked = {}, set()
        for clue in noted.get("mention", ()):
            self.asked.add((clue.file, clue.data["code"]))
            kind, _, file, name = clue.leads[0]
            found = says.get((file, name)) if kind == "value" else None
            if isinstance(found, dict):
                found = found.get(clue.data["code"].partition(".")[2])
            if isinstance(found, str):
                self.known[clue.file, clue.data["code"]] = found

    def of(self, file, code):
        """
        Say what some code means.

        Parameters
        ----------
        file : str
            The file it is in.
        code : str
            What `Texts.said` gave for it.

        Returns
        -------
        str
            The text, or the code when nothing says what it stands for.
        """
        return self.known.get((file, code), code)

    def is_open(self, file, code):
        """
        Tell whether some code may mean something else each time it runs.

        Parameters
        ----------
        file : str
            The file it is in.
        code : str
            What `Texts.said` gave for it.

        Returns
        -------
        bool
            Whether it may, as with a parameter or a text that is put together.
        """
        if (file, code) in self.asked:
            return (file, code) not in self.known and not NAMES_IT.fullmatch(code)
        return code.startswith("`") or "(" in code

    def fixed(self, file, code, sure):
        """
        Say what some code means, if it surely means the same wherever it stands.

        Parameters
        ----------
        file : str
            The file it is in.
        code : str
            What `Texts.read` gave for it.
        sure : bool
            Whether that is the text itself.

        Returns
        -------
        str or None
            The text. The code of a constant that no file here explains, such as one from a package. None for a value made while
            the code runs.
        """
        known = self.known.get((file, code))
        return code if known is None and (sure or NAMES_IT.fullmatch(code)) else known


def _constants(root):
    """
    List the constants at the top of a file that hold a text.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Yields
    ------
    name : str
        What it is called.
    says : str or dict of str to str
        For ``process.env.TIME || "0 3 * * *"``, the part that counts when nothing is set. For ``eventType("mail/sent")`` of
        Inngest, the event. For an ``enum`` or an object, the texts in it by their names.
    line : int
        Where it is.
    """
    for part in root.named_children:
        declared = part.child_by_field_name("declaration") if part.type == "export_statement" else part
        if declared is None:
            continue
        if declared.type == "enum_declaration":
            members = [one for one in declared.child_by_field_name("body").named_children if one.type == "enum_assignment"]
            says = _strings((field(one, "name"), one.child_by_field_name("value")) for one in members)
            if says:
                yield field(declared, "name"), says, declared.start_point.row + 1
        for item in declared.named_children if declared.type == "lexical_declaration" else ():
            value = unwrapped(item.child_by_field_name("value")) if item.type == "variable_declarator" else None
            if value is not None and value.type == "binary_expression" and field(value, "operator") in ("||", "??"):
                value = unwrapped(value.child_by_field_name("right"))
            if value is not None and value.type == "call_expression" and dotted(called(value)) == "eventType" and given(value):
                value = given(value)[0]
            if value is None or value.type not in ("string", "object"):
                continue
            pairs = [(field(one, "key"), one.child_by_field_name("value")) for one in value.named_children if one.type == "pair"]
            says = unquoted(value) if value.type == "string" else _strings(pairs)
            if says or value.type == "string":
                yield field(item, "name"), says, item.start_point.row + 1


def _strings(pairs):
    """
    Keep the values that are a text.

    Parameters
    ----------
    pairs : iterable of tuple of (str, tree_sitter.Node)
        Names and values.

    Returns
    -------
    dict of str to str
        The texts by name.
    """
    return {name: unquoted(unwrapped(value)) for name, value in pairs if unwrapped(value).type == "string"}
