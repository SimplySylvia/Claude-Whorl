"""Tell whether anything can change what a loop's condition reads."""

from .modules import names_in
from .syntax import WRAPPERS, text, unwrapped

FUNCTIONS = {
    "function_declaration",
    "function_expression",
    "generator_function_declaration",
    "generator_function",
    "arrow_function",
    "method_definition",
}
"""Code that runs when it is called, not where it stands."""

SAME_VALUE = {"===", "!==", "==", "!=", "&&", "||", "??", "!", "typeof"}
"""Operators whose answer about an object doesn't change when something inside the object does."""

BY_SIZE = {"<", "<=", ">", ">="}
"""Operators that compare by size. With a number on one side, the other side is taken to be a number too."""

BLOCKS = {"statement_block", "for_statement", "for_in_statement", "switch_body", "catch_clause", "class_static_block"}
"""Code that a ``let`` or a ``const`` belongs to."""

LITERALS = {"number", "string", "true", "false", "null", "undefined"}
"""Values written out in the code."""

PLAIN = {"number", "string", "true", "false", "binary_expression", "unary_expression", "template_string"}
"""Values that have nothing inside them to change."""


class Conditions:
    """
    Answers for the loops of one file.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Notes
    -----
    The file is only walked when a loop's condition is simple enough to be sure about, which few are.
    """

    def __init__(self, root):
        self.root = root
        self.made, self.writes, self.shared = None, {}, {}

    def fixed(self, loop):
        """
        List what a loop's condition reads, if nothing can change it while the loop runs.

        Parameters
        ----------
        loop : tree_sitter.Node
            The loop.

        Returns
        -------
        list of str
            The names, sorted. Empty when one of them may change, and when the condition reads anything but variables made in
            this file.
        """
        condition = None if loop.type == "for_in_statement" else loop.child_by_field_name("condition")
        read = _reads(condition)
        if not read:
            return []
        if self.made is None:
            self.made = {}
            self._walk()
        if not all(self._stays(node, beside, loop) for node, beside in read):
            return []
        return sorted({text(node) for node, _ in read})

    def _stays(self, node, beside, loop):
        """
        Tell whether a variable stays the same while a loop runs.

        Parameters
        ----------
        node : tree_sitter.Node
            Where the loop's condition reads it.
        beside : tree_sitter.Node or None
            What it is compared with by size, when what is inside it matters. The variable itself when that can't be told.
        loop : tree_sitter.Node
            The loop.

        Returns
        -------
        bool
            Whether it does.
        """
        name, scope = text(node), self._scope(node)
        if scope is None:
            return False
        function = _function_of(loop)
        # A variable of an outer function can also be changed by another call of the same function.
        outside = self.made[scope, name]["function"] != function
        for place in self.writes.get(name, ()):
            if self._scope(place) == scope and (outside or _within(place, loop) or _function_of(place) != function):
                return False
        if beside is None or self._is_plain(node) or self._is_plain(beside):
            return True
        places = [place for place in self.shared.get(name, ()) if self._scope(place) == scope]
        return not places or not (outside or any(_function_of(place) == function for place in places))

    def _scope(self, node):
        """
        Find the variable that a name stands for.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with the name.

        Returns
        -------
        int or None
            The id of the block it is made in. None when this file doesn't make it.
        """
        name = text(node)
        while node is not None and (node.id, name) not in self.made:
            node = node.parent
        return None if node is None else node.id

    def _is_plain(self, node):
        """
        Tell whether a value is a number, a text or a yes or no, which have nothing inside them to change.

        Parameters
        ----------
        node : tree_sitter.Node
            The value.

        Returns
        -------
        bool
            Whether it surely is.
        """
        node = unwrapped(node)
        if node.type != "identifier":
            return node.type in PLAIN
        scope = self._scope(node)
        return scope is not None and self.made[scope, text(node)]["plain"]

    def _walk(self):
        """Find every place in the file that makes a variable, gives it a value, or gets at what is in it."""
        waiting = [self.root]
        while waiting:
            node = waiting.pop()
            waiting.extend(node.named_children)
            kind = node.type
            if kind in ("assignment_expression", "augmented_assignment_expression"):
                self._write(node.child_by_field_name("left"))
            elif kind == "update_expression":
                self._write(node.child_by_field_name("argument"))
            elif kind == "for_in_statement":
                made = node.child_by_field_name("kind")
                if made is not None:
                    self._make(node.child_by_field_name("left"), node, text(made) == "var", False)
                self._write(node.child_by_field_name("left"))
            elif kind == "variable_declarator":
                self._declare(node)
            elif kind in ("required_parameter", "optional_parameter"):
                self._make(node.child_by_field_name("pattern"), node, True, _is_plain_type(node))
            elif kind == "arrow_function" and node.child_by_field_name("parameter") is not None:  # a => a.b
                self._make(node.child_by_field_name("parameter"), node, True, False)
            elif kind == "catch_clause" and node.child_by_field_name("parameter") is not None:
                self._make(node.child_by_field_name("parameter"), node, False, False)
            elif kind in ("identifier", "shorthand_property_identifier") and _is_shared(node):
                self.shared.setdefault(text(node), []).append(node)

    def _declare(self, node):
        """
        Note the variables of one part of a declaration.

        Parameters
        ----------
        node : tree_sitter.Node
            The part, such as ``a = 1``.
        """
        pattern, value = node.child_by_field_name("name"), unwrapped(node.child_by_field_name("value"))
        plain = _is_plain_type(node) or (value is not None and value.type in PLAIN)
        old = node.parent.type == "variable_declaration"
        self._make(pattern, node, old, plain and pattern.type == "identifier")
        if old and value is not None:  # A var may be there twice: while (a) { var a = next() }
            self._write(pattern)

    def _make(self, pattern, place, whole, plain):
        """
        Note that variables are made.

        Parameters
        ----------
        pattern : tree_sitter.Node
            Their name, or a pattern that takes a value apart.
        place : tree_sitter.Node
            Where.
        whole : bool
            Whether they last for the whole function and not only the block, as a ``var`` and a parameter do.
        plain : bool
            Whether they hold a number, a text or a yes or no.
        """
        while place.parent is not None and place.type not in FUNCTIONS and (whole or place.type not in BLOCKS):
            place = place.parent
        for name in names_in(pattern):
            before = self.made.get((place.id, name))
            plain = plain and (before is None or before["plain"])
            self.made[place.id, name] = {"function": _function_of(place), "plain": plain}

    def _write(self, target):
        """
        Note that variables get a value.

        Parameters
        ----------
        target : tree_sitter.Node
            What is on the left of the ``=``.
        """
        waiting = [target]
        while waiting:  # [a, b] = [b, a]
            node = waiting.pop()
            if node.type in ("identifier", "shorthand_property_identifier_pattern"):
                self.writes.setdefault(text(node), []).append(node)
            elif node.type not in ("member_expression", "subscript_expression"):  # a.b = c gives a no new value
                waiting.extend(node.named_children)


def _reads(condition):
    """
    List the variables a condition reads.

    Parameters
    ----------
    condition : tree_sitter.Node or None
        The condition.

    Returns
    -------
    list of tuple of (tree_sitter.Node, tree_sitter.Node or None)
        Each place that reads one. With it, when the answer depends on what is inside the variable, as ``day < end`` does for
        two dates: what it is compared with, or the variable again if that can't be told. Empty when the condition holds a
        call, a field, an assignment or anything else that may change by itself.
    """
    found, waiting = [], [(condition, None)] if condition is not None else []
    while waiting:
        node, beside = waiting.pop()
        if node.type == "identifier":
            found.append((node, beside))
        elif node.type in WRAPPERS:
            waiting.append((unwrapped(node), beside))
        elif node.type == "expression_statement" and node.named_children:  # for (; a; )
            waiting.append((node.named_children[0], beside))
        elif node.type in ("binary_expression", "unary_expression", "ternary_expression"):
            operator = node.child_by_field_name("operator")
            parts = [child for child in node.named_children if child.type != "comment"]
            if beside is None and (operator is None or operator.type in SAME_VALUE):
                waiting.extend((part, None) for part in parts)
            elif operator is not None and operator.type in BY_SIZE:
                waiting.extend(zip(parts, reversed(parts)))
            else:
                waiting.extend((part, part) for part in parts)
        elif node.type not in LITERALS:
            return []
    return found


def _is_shared(name):
    """
    Tell whether code gets hold of a variable's value, and so could change what is inside it.

    Parameters
    ----------
    name : tree_sitter.Node
        A place with the variable's name.

    Returns
    -------
    bool
        False where it is only made, compared or counted with. True for ``day.setDate(1)``, ``move(day)`` and ``a = day``.
    """
    parent = name.parent
    while parent is not None and parent.type in WRAPPERS:
        name, parent = parent, parent.parent
    if parent.type in ("binary_expression", "unary_expression"):
        return parent.child_by_field_name("operator").type in ("&&", "||", "??")
    if parent.type == "variable_declarator":
        return parent.child_by_field_name("name") != name
    if parent.type in ("assignment_expression", "augmented_assignment_expression"):
        return parent.child_by_field_name("left") != name
    return parent.type not in ("required_parameter", "optional_parameter", "update_expression")


def _is_plain_type(node):
    """
    Tell whether a variable or a parameter is said to be a number, a text or a yes or no.

    Parameters
    ----------
    node : tree_sitter.Node
        Where it is made.

    Returns
    -------
    bool
        Whether it is.
    """
    stated = node.child_by_field_name("type")
    return stated is not None and len(stated.named_children) == 1 and stated.named_children[0].type == "predefined_type" and (
        text(stated.named_children[0]) in ("number", "string", "boolean", "bigint")
    )


def _function_of(node):
    """
    Find the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    int or None
        The id of the function's node. None for code outside every function.
    """
    while node is not None and node.type not in FUNCTIONS:
        node = node.parent
    return None if node is None else node.id


def _within(node, loop):
    """
    Tell whether some code runs again with each turn of a loop.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether it is in the loop. What a ``for`` starts with isn't.
    """
    start = loop.child_by_field_name("initializer")
    if start is not None and start.start_byte <= node.start_byte < start.end_byte:
        return False
    return loop.start_byte <= node.start_byte < loop.end_byte
