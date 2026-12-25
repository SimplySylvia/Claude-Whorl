"""Which variable a name in a file stands for, and what the file does to it."""

from .modules import names_in
from .syntax import WRAPPERS, called, text, unwrapped

FUNCTIONS = {
    "function_declaration",
    "function_expression",
    "generator_function_declaration",
    "generator_function",
    "arrow_function",
    "method_definition",
}
"""Code that runs when it is called, not where it stands."""

BLOCKS = {"statement_block", "for_statement", "for_in_statement", "switch_body", "catch_clause", "class_static_block"}
"""Code that a ``let`` or a ``const`` belongs to."""

PLAIN = {"number", "string", "true", "false", "binary_expression", "unary_expression", "template_string"}
"""Values that have nothing inside them to change."""

TYPED = {"required_parameter", "optional_parameter", "variable_declarator"}
"""Code that makes variables and may say their type."""


class Variables:
    """
    The variables of one file.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Notes
    -----
    The file is only walked when something is asked, which few files need.
    """

    def __init__(self, root):
        self.root = root
        self.made, self.writes, self.shared = None, {}, {}

    def home(self, node):
        """
        Find the function that a variable is made in.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with its name.

        Returns
        -------
        int or str or None
            The function, as `function_of` gives it, or ``<file>`` for the top of the file. None when this file doesn't make it.
        """
        scope = self._scope(node)
        return None if scope is None else self.made[scope, text(node)]["function"]

    def written(self, node):
        """
        List the places that give a variable a value, after it is made.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with its name.

        Returns
        -------
        list of tree_sitter.Node
            Its name in each of them.
        """
        scope = self._scope(node)
        return [place for place in self.writes.get(text(node), ()) if self._scope(place) == scope]

    def handed_over(self, node):
        """
        List the places where code gets hold of what is in a variable, and so could change it.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with its name.

        Returns
        -------
        list of tree_sitter.Node
            Its name in each of them.
        """
        scope = self._scope(node)
        return [place for place in self.shared.get(text(node), ()) if self._scope(place) == scope]

    def same(self, one, other):
        """
        Tell whether two names stand for the same variable.

        Parameters
        ----------
        one, other : tree_sitter.Node
            Two places with a name.

        Returns
        -------
        bool
            Whether they do. Two of the same name that this file doesn't make are the same.
        """
        return text(one) == text(other) and self._scope(one) == self._scope(other)

    def made_within(self, node, place):
        """
        Tell whether a variable is made in some code.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with its name.
        place : tree_sitter.Node
            The code, such as a loop.

        Returns
        -------
        bool
            Whether it is. False when this file doesn't make it.
        """
        scope = self._scope(node)
        return scope is not None and place.start_byte <= self.made[scope, text(node)]["at"] < place.end_byte

    def same_every_turn(self, node, loop, inside=True):
        """
        Tell whether a name in a loop stands for the same thing in every turn.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with the name.
        loop : tree_sitter.Node
            The loop.
        inside : bool, optional
            Whether what is inside it has to stay the same too.

        Returns
        -------
        bool
            False when the variable is made in the loop, gets a value there, or has something inside it set there, as in
            ``page.start = 10`` and ``ids.push(1)``.
        """
        if self.made_within(node, loop) or any(within(place, loop) for place in self.written(node)):
            return False
        return not inside or not any(within(place, loop) and _is_changed_inside(place) for place in self.handed_over(node))

    def is_plain(self, node):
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

    def stated(self, node):
        """
        Find what the code says about the type of a variable.

        Parameters
        ----------
        node : tree_sitter.Node
            A place with its name.

        Returns
        -------
        tree_sitter.Node or None
            The type. None when the code doesn't say.
        str or None
            The field of that type that the variable holds, as ``status`` does in ``({ status }: Order)``. None when it holds the
            whole.
        """
        scope = self._scope(node)
        return (None, None) if scope is None else self.made[scope, text(node)]["stated"]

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
        if self.made is None:
            self.made = {}
            self._walk()
        name = text(node)
        while node is not None and (node.id, name) not in self.made:
            node = node.parent
        return None if node is None else node.id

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
        kind = place.child_by_field_name("type") if place.type in TYPED else None
        while place.parent is not None and place.type not in FUNCTIONS and (whole or place.type not in BLOCKS):
            place = place.parent
        for name in names_in(pattern):
            before = self.made.get((place.id, name))
            plain = plain and (before is None or before["plain"])
            stated = _part(pattern, name, kind) if before is None else (None, None)
            self.made[place.id, name] = {
                "function": function_of(place),
                "plain": plain,
                "at": pattern.start_byte,
                "stated": stated,
            }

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


def _part(pattern, name, kind):
    """
    Find the part of a type that one variable of a pattern holds.

    Parameters
    ----------
    pattern : tree_sitter.Node
        A name, or a pattern that takes a value apart.
    name : str
        The variable.
    kind : tree_sitter.Node or None
        What the code says about the type of the whole.

    Returns
    -------
    tree_sitter.Node or None
        The type. None when it isn't clear.
    str or None
        The field of it, or None for the whole.
    """
    if kind is None or pattern.type == "identifier":
        return kind, None
    for part in pattern.named_children if pattern.type == "object_pattern" else ():
        if part.type == "object_assignment_pattern":  # { status = "open" }
            part = part.child_by_field_name("left")
        if part.type == "shorthand_property_identifier_pattern" and text(part) == name:
            return kind, name
        if part.type == "pair_pattern" and text(part.child_by_field_name("value")) == name:
            return kind, text(part.child_by_field_name("key"))
    return None, None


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


def _is_changed_inside(name):
    """
    Tell whether something inside a variable's value is set, or a method that could do so is called on it.

    Parameters
    ----------
    name : tree_sitter.Node
        A place with the variable's name.

    Returns
    -------
    bool
        True for ``a.b = c``, ``a[0]++``, ``delete a.b`` and ``a.push(b)``.
    """
    node = name
    while node.parent.type in ("member_expression", "subscript_expression", *WRAPPERS) and node.parent.named_children[0] == node:
        node = node.parent
    if node == name:
        return False
    parent = node.parent
    if parent.type in ("assignment_expression", "augmented_assignment_expression"):
        return parent.child_by_field_name("left") == node
    if parent.type == "unary_expression":
        return parent.child_by_field_name("operator").type == "delete"
    return parent.type == "update_expression" or (parent.type == "call_expression" and called(parent) == node)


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


def function_of(node):
    """
    Find the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    int or str
        The id of the function's node. ``<file>`` for code outside every function.
    """
    while node is not None and node.type not in FUNCTIONS:
        node = node.parent
    return "<file>" if node is None else node.id


def within(node, loop):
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
