"""Read what Python code gives to a call, and which text a name stands for."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from ..texts import ABOUT, LONGEST

STARTS = re.compile(r"^[A-Za-z]*('''|\"\"\"|'|\")")
"""How a text starts: letters such as ``r`` or ``f``, and the quotes."""


def given(call):
    """
    Take apart what a call is given.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    placed : list of tree_sitter.Node
        The values without a name, in order.
    named : dict of str to tree_sitter.Node
        The others.
    """
    placed, named = [], {}
    listed = call.child_by_field_name("arguments")
    for part in listed.named_children if listed is not None else ():
        if part.type == "keyword_argument":
            named[text(part.child_by_field_name("name"))] = part.child_by_field_name("value")
        elif part.type != "comment":
            placed.append(part)
    return placed, named


def decorators(function):
    """
    List what stands above a function.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Returns
    -------
    list of tree_sitter.Node
        The code after each ``@``.
    """
    around = function.parent
    if around is None or around.type != "decorated_definition":
        return []
    return [part.named_children[0] for part in around.named_children if part.type == "decorator"]


class Values:
    """
    The texts in one file, and the names that stand for one.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    """

    def __init__(self, seen):
        self.constants, self.asked = {}, {}
        for part in seen.root.named_children:
            self._keep(part.child_by_field_name("definition") or part)

    def _keep(self, node):
        """
        Keep a text at the top of the file, or those in a class there.

        Parameters
        ----------
        node : tree_sitter.Node
            A statement.
        """
        line = node.start_point.row + 1
        if node.type == "class_definition":
            pairs = [_assigned(part) for part in node.child_by_field_name("body").named_children]
            says = {name: plain(value) for name, value in filter(None, pairs) if plain(value) is not None}
            if says:
                self.constants[text(node.child_by_field_name("name"))] = says, line
        elif found := _assigned(node):
            name, value = found
            made = dotted(value.child_by_field_name("function")) if value.type == "call" else None
            if plain(value) is not None:
                self.constants[name] = plain(value), line
            elif made in self.constants and isinstance(self.constants[made][0], dict):  # settings = Settings()
                self.constants[name] = self.constants[made][0], line

    def read(self, node, function="<file>"):
        """
        Read a text.

        Parameters
        ----------
        node : tree_sitter.Node
            The value.
        function : str, optional
            The function it is in.

        Returns
        -------
        str
            The text. A part that other code decides stays as code, such as ``${settings.API}/users``.
        """
        if node.type == "parenthesized_expression" and node.named_children:
            return self.read(node.named_children[0], function)
        if node.type == "concatenated_string":
            return "".join(self.read(part, function) for part in node.named_children)
        if node.type == "binary_operator" and text(node.child_by_field_name("operator")) == "+":
            return "".join(self.read(node.child_by_field_name(side), function) for side in ("left", "right"))
        if node.type == "string":
            if not any(part.type == "interpolation" for part in node.named_children):
                return plain(node)
            said = [self._meant(part.named_children[0], function) if part.type == "interpolation" else text(part)
                    for part in node.named_children if part.type in ("interpolation", "string_content")]  # fmt: skip
            return "".join(said)
        return self._meant(node, function)

    def _meant(self, node, function):
        """
        Say what some code in the place of a text stands for.

        Parameters
        ----------
        node : tree_sitter.Node
            The code.
        function : str
            The function it is in.

        Returns
        -------
        str
            The text of a constant of this file. Else the code between ``${`` and ``}``, which `mounts` may know more about.
        """
        code = " ".join(text(node).split())[:LONGEST].removesuffix(".value")
        if node.type not in ("identifier", "attribute"):
            return "${" + code + "}"
        name, _, member = code.partition(".")
        says = self.constants.get(name, (None,))[0]
        says = says.get(member) if isinstance(says, dict) else None if member else says
        if says is None:
            self.asked.setdefault(code, (function, node.start_point.row + 1))
            return "${" + code + "}"
        return says

    def clues(self):
        """
        Note what other files need to know, and what this one needs from them.

        Yields
        ------
        facts.seen.Clue
            ``constant`` and ``mention``, as `entries.texts.Texts.clues` says.
        """
        for name, (says, line) in self.constants.items():
            if ABOUT.search(name) or isinstance(says, dict) and any(map(ABOUT.search, says)):
                yield Clue("<file>", None, {"is": "constant", "name": name, "says": says}, [line])
        for code, (function, line) in self.asked.items():
            yield Clue(function, None, {"is": "mention", "code": code}, [line], [{"name": code}])


def plain(node):
    """
    Read a text that is written out.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    str or None
        What is between the quotes. None for anything else.
    """
    if node.type != "string" or any(part.type == "interpolation" for part in node.named_children):
        return None
    start = STARTS.match(text(node))
    return text(node)[start.end() : -len(start[1])]


def _assigned(node):
    """
    Read a statement that gives a name a value.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    tuple of (str, tree_sitter.Node) or None
        The name and the value.
    """
    if node.type != "expression_statement" or node.named_children[0].type != "assignment":
        return None
    left, right = (node.named_children[0].child_by_field_name(side) for side in ("left", "right"))
    return (text(left), right) if left.type == "identifier" and right is not None else None
