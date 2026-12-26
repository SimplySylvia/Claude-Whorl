"""Break a loop into blocks: runs of code that always go together, and the ways from one to the next."""

from .syntax import text, unwrapped

HEAD = 0
"""The number of the block that decides whether to go round. A way back to it is another turn of the loop."""

LOOPS = ("for_statement", "for_in_statement", "while_statement", "do_statement")

NOT_RUN = ("comment", "empty_statement", "function_declaration", "generator_function_declaration", "class_declaration")
"""Statements that do nothing at the place where they stand."""

TYPES = ("interface_declaration", "type_alias_declaration", "enum_declaration")
"""Statements that only say what something looks like."""

NOT_WORTH_SAYING = (*NOT_RUN, *TYPES, "break_statement", "throw_statement")
"""Statements to leave out when nothing leads to them. A ``break`` after a ``return`` is a habit in a ``switch``, and a ``throw``
there says that the writer knows."""

LONGEST = 80
"""How much of a condition or a step is kept."""


def loop_blocks(node, numbers, walk=None):
    """
    Break a loop into blocks.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.
    numbers : dict of int to int
        The number of each loop in the file, by its node's id.
    walk : type, optional
        The walk for the language, `Walk` for TypeScript by default.

    Returns
    -------
    blocks : list of dict
        Each has a ``kind``: ``head``, ``step``, ``if``, ``switch``, ``try``, or ``loop`` for a loop inside this one, which has
        its number under ``loop``. ``text`` is what it decides on, or the code of a step. ``next`` lists where it can go: the
        number of a block, or ``out``, ``return`` or ``throw``, each with how it gets there.
    lines : list of list of int
        The first and last line of each.
    dead : list of dict
        Code that can never run. ``why`` is ``after``, for what follows a statement that always leaves, or the condition that
        always says the same. ``text`` is the code.
    dead_lines : list of list of int
        For each of those, the line that shuts it off, then its own first and last line.
    """
    walk = (walk or Walk)(node, numbers)
    walk.run()
    if walk.jumps:
        return walk.blocks, walk.lines, [], []
    return walk.blocks, walk.lines, walk.dead, walk.dead_lines


def _short(node):
    """
    Write a condition on one line.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The condition.

    Returns
    -------
    str
        Its code without the brackets around it, cut when it is long.
    """
    if node is None or node.type == "empty_statement":  # for (;;)
        return ""
    if node.type == "parenthesized_expression" and node.named_children:
        node = node.named_children[0]
    return cut(words(node))


def words(node):
    """
    Write code on one line.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    str
        It, with every run of spaces and line ends made one space.
    """
    return " ".join(text(node).split())


def cut(said):
    """
    Shorten a text that is too long to keep.

    Parameters
    ----------
    said : str
        The text.

    Returns
    -------
    str
        At most `LONGEST` characters.
    """
    return said if len(said) <= LONGEST else said[: LONGEST - 1] + "…"


def _always(condition):
    """
    Tell what a condition always says.

    Parameters
    ----------
    condition : tree_sitter.Node
        The condition.

    Returns
    -------
    bool or None
        None when it can say both. Only values written in the condition itself count, not a constant with a name.
    """
    condition = unwrapped(condition)
    if condition.type in ("true", "false", "null", "undefined"):
        return condition.type == "true"
    if condition.type == "number":
        return text(condition) != "0"
    if condition.type == "unary_expression" and condition.child_by_field_name("operator").type == "!":
        said = _always(condition.child_by_field_name("argument"))
        return None if said is None else not said
    if condition.type == "binary_expression":
        settles = {"&&": False, "||": True}.get(condition.child_by_field_name("operator").type)
        sides = [_always(condition.child_by_field_name(side)) for side in ("left", "right")]
        if settles is not None and settles in sides:
            return settles
        if settles is not None and sides == [not settles, not settles]:
            return not settles
    return None


def _head(node):
    """
    Write what decides whether a loop goes round again.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.

    Returns
    -------
    str
        Its condition, or ``order of orders``. It is empty for ``for (;;)``.
    """
    if node.type != "for_in_statement":
        return _short(node.child_by_field_name("condition"))
    word = "of" if any(child.type == "of" for child in node.children) else "in"
    return f"{_short(node.child_by_field_name('left'))} {word} {_short(node.child_by_field_name('right'))}"


def _would_run(node):
    """
    Tell whether a statement would do something if anything led to it.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        False for a type, for a function, which can be used from above, and for a variable that gets no value.
    """
    if node.type in ("variable_declaration", "lexical_declaration"):
        return any(part.child_by_field_name("value") is not None for part in node.named_children)
    return node.type not in NOT_WORTH_SAYING


class Walk:
    """
    One walk through a loop's body.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.
    numbers : dict of int to int
        As in `loop_blocks`.

    Attributes
    ----------
    blocks, lines : list
        As `loop_blocks` returns them.
    label : str or None
        The loop's own label, for ``continue outer``.
    apart : bool
        Whether the next statement starts a new block even if it follows straight on.
    dead, dead_lines : list
        As `loop_blocks` returns them.
    jumps : bool
        Whether a label stands on something that isn't a loop. A ``break`` to it isn't followed, so what can run isn't sure.

    Notes
    -----
    A way that isn't connected yet is a pair: the block it leaves, and how. Each step takes the ways that lead to it and
    gives back the ways that lead on. ``breaks`` and ``errors`` collect the ways out of a ``switch`` and out of a ``try``. They
    are None when there is no such thing around the statement.
    """

    not_run = NOT_RUN
    short, head = staticmethod(_short), staticmethod(_head)
    always, would_run = staticmethod(_always), staticmethod(_would_run)

    def __init__(self, node, numbers):
        self.node, self.numbers = node, numbers
        self.blocks, self.lines, self.apart = [], [], False
        self.dead, self.dead_lines, self.jumps = [], [], False
        labelled = node.parent is not None and node.parent.type == "labeled_statement"
        self.label = text(node.parent.child_by_field_name("label")) if labelled else None

    def run(self):
        """Walk the loop and connect its end to its head."""
        condition = self.head(self.node)
        self.block("head", self.node, [], text=condition)
        self.lines[HEAD][1] = self.lines[HEAD][0]
        for block, how in self.statement(self.node.child_by_field_name("body"), [(HEAD, "yes")], None, None):
            self.go([(block, "back" if how == "next" else how)], HEAD)
        if condition not in ("", "true", "True", "1"):
            self.go([(HEAD, "no")], "out")

    def block(self, kind, node, ways, **more):
        """
        Start a block.

        Parameters
        ----------
        kind : str
            Its kind.
        node : tree_sitter.Node
            Its code.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        **more : object
            Its other fields.

        Returns
        -------
        int
            Its number.
        """
        self.blocks.append({"kind": kind, **more, "next": []})
        self.lines.append([node.start_point.row + 1, node.end_point.row + 1])
        self.apart = False
        self.go(ways, len(self.blocks) - 1)
        return len(self.blocks) - 1

    def go(self, ways, to):
        """
        Connect ways to where they lead.

        Parameters
        ----------
        ways : list of tuple of (int, str)
            The ways.
        to : int or str
            A block's number, or ``out``, ``return`` or ``throw``.
        """
        for block, how in ways:
            self.blocks[block]["next"].append([to, how])

    def statements(self, nodes, ways, breaks, errors):
        """
        Walk statements that follow each other.

        Parameters
        ----------
        nodes : list of tree_sitter.Node
            The statements.
        ways : list of tuple of (int, str)
            The ways that lead to the first.
        breaks, errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on from the last. Code that nothing leads to is left out.
        """
        led, before = bool(ways), None
        for node in nodes:
            if ways and node.type not in self.not_run:
                ways, before = self.statement(node, ways, breaks, errors), node
            elif led and not ways and self.would_run(node):
                self.never("after", before, node, nodes[-1])
                break
        return ways

    def never(self, why, shut, first, last):
        """
        Note code that can never run.

        Parameters
        ----------
        why : str
            As in `loop_blocks`.
        shut : tree_sitter.Node
            What shuts it off.
        first, last : tree_sitter.Node
            Its first and last statement.
        """
        self.dead.append({"why": why, "text": cut(words(first))})
        self.dead_lines.append([shut.end_point.row + 1, first.start_point.row + 1, last.end_point.row + 1])

    def statement(self, node, ways, breaks, errors):
        """
        Walk one statement.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        kind = node.type
        if kind in NOT_RUN:
            return ways
        if kind == "statement_block":
            return self.statements(node.named_children, ways, breaks, errors)
        if kind == "labeled_statement":
            self.jumps = self.jumps or node.child_by_field_name("body").type not in LOOPS
            return self.statement(node.child_by_field_name("body"), ways, breaks, errors)
        if kind == "if_statement":
            return self._if(node, ways, breaks, errors)
        if kind == "switch_statement":
            return self._switch(node, ways, errors)
        if kind == "try_statement":
            return self._try(node, ways, breaks, errors)
        if kind in LOOPS:
            return self._inner_loop(node, ways, errors)
        block = self.step(node, ways)
        if kind in ("return_statement", "throw_statement", "break_statement", "continue_statement"):
            self._leave(node, block, breaks, errors)
            return []
        return [(block, "next")]

    def step(self, node, ways):
        """
        Put a plain statement in the block before it, or start one.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.

        Returns
        -------
        int
            The block's number.
        """
        before, how = ways[0]
        if len(ways) == 1 and how == "next" and self.blocks[before]["kind"] == "step" and not self.apart:
            self.lines[before][1] = node.end_point.row + 1
            self.blocks[before]["text"] = cut(f"{self.blocks[before]['text']} {words(node)}")
            return before
        return self.block("step", node, ways, text=cut(words(node)))

    def _leave(self, node, block, breaks, errors):
        """
        Connect a statement that jumps.

        Parameters
        ----------
        node : tree_sitter.Node
            A ``return``, ``throw``, ``break`` or ``continue``.
        block : int
            The block it ends.
        breaks, errors : list or None
            As in the class's notes.
        """
        kind = node.type.removesuffix("_statement")
        label = node.child_by_field_name("label")
        own = label is None or text(label) == self.label
        if kind == "throw" and errors is not None:
            errors.append((block, "throw"))
        elif kind == "break" and label is None and breaks is not None:
            breaks.append((block, "break"))
        elif kind == "continue" and own:
            self.go([(block, "continue")], HEAD)
        else:
            self.go([(block, kind)], kind if kind in ("return", "throw") else "out")

    def _if(self, node, ways, breaks, errors):
        """
        Walk an ``if`` and its ``else``.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on from both sides.
        """
        block = self.block("if", node, ways, text=_short(node.child_by_field_name("condition")))
        self.lines[block][1] = node.child_by_field_name("condition").end_point.row + 1
        yes = self.statement(node.child_by_field_name("consequence"), [(block, "yes")], breaks, errors)
        other = node.child_by_field_name("alternative")
        said = _always(node.child_by_field_name("condition"))
        never = {True: other and other.named_children[-1], False: node.child_by_field_name("consequence")}.get(said)
        if never is not None:
            self.never(self.blocks[block]["text"], node.child_by_field_name("condition"), never, never)
        no = [(block, "no")]
        return yes + (no if other is None else self.statements(other.named_children, no, breaks, errors))

    def _switch(self, node, ways, errors):
        """
        Walk a ``switch``. A case with no ``break`` runs on into the next.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        block = self.block("switch", node, ways, text=_short(node.child_by_field_name("value")))
        self.lines[block][1] = node.child_by_field_name("value").end_point.row + 1
        breaks, running, default = [], [], False
        for case in node.child_by_field_name("body").named_children:
            if case.type == "comment":
                continue
            value = case.child_by_field_name("value")
            default = default or value is None
            running = [*running, (block, "default" if value is None else _short(value))]
            running = self.statements(case.children_by_field_name("body"), running, breaks, errors)
        return breaks + running + ([] if default else [(block, "no")])

    def _try(self, node, ways, breaks, errors):
        """
        Walk a ``try``. Anything in it may fail, so one way leads from its start to its ``catch``.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        block = self.block("try", node, ways)
        self.lines[block][1] = self.lines[block][0]
        handler, last = node.child_by_field_name("handler"), node.child_by_field_name("finalizer")
        caught = errors if handler is None else [(block, "error")]
        ways = self.statements(node.child_by_field_name("body").named_children, [(block, "next")], breaks, caught)
        self.apart = True
        if handler is not None:
            ways = ways + self.statements(handler.child_by_field_name("body").named_children, caught, breaks, errors)
            self.apart = True
        if last is not None:
            ways = self.statements(last.child_by_field_name("body").named_children, ways, breaks, errors)
            self.apart = True
        return ways

    def _inner_loop(self, node, ways, errors):
        """
        Make one block of a loop inside this one, with the ways it can leave both.

        Parameters
        ----------
        node : tree_sitter.Node
            The inner loop.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        errors : list or None
            As in the class's notes.

        Returns
        -------
        list of tuple of (int, str)
            The way that leads on when it ends.
        """
        block = self.block("loop", node, ways, text=_head(node), loop=self.numbers[node.id])
        waiting, found = [node.child_by_field_name("body")], {}
        while waiting:
            part = waiting.pop()
            if part.type in ("return_statement", "throw_statement", "break_statement", "continue_statement"):
                label = part.child_by_field_name("label")
                if part.type[0] in "rt" or (label is not None and text(label) == self.label):
                    found.setdefault(part.type, part)
            elif part.type.endswith("statement") or part.type in ("statement_block", "else_clause", "catch_clause") or (
                part.type in ("finally_clause", "switch_body", "switch_case", "switch_default")
            ):
                waiting.extend(part.named_children)
        for kind in sorted(found):
            self._leave(found[kind], block, None, errors)
        return [(block, "next")]
