"""Break a loop into blocks: runs of code that always go together, and the ways from one to the next."""

from .syntax import text

HEAD = 0
"""The number of the block that decides whether to go round. A way back to it is another turn of the loop."""

LOOPS = ("for_statement", "for_in_statement", "while_statement", "do_statement")

NOT_RUN = ("comment", "empty_statement", "function_declaration", "generator_function_declaration", "class_declaration")
"""Statements that do nothing at the place where they stand."""

LONGEST = 80
"""How much of a condition or a step is kept."""


def loop_blocks(node, numbers):
    """
    Break a loop into blocks.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.
    numbers : dict of int to int
        The number of each loop in the file, by its node's id.

    Returns
    -------
    blocks : list of dict
        Each has a ``kind``: ``head``, ``step``, ``if``, ``switch``, ``try``, or ``loop`` for a loop inside this one, which has
        its number under ``loop``. ``text`` is what it decides on, or the code of a step. ``next`` lists where it can go: the
        number of a block, or ``out``, ``return`` or ``throw``, each with how it gets there.
    lines : list of list of int
        The first and last line of each.
    """
    walk = _Walk(node, numbers)
    walk.run()
    return walk.blocks, walk.lines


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
    return _cut(_words(node))


def _words(node):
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


def _cut(words):
    """
    Shorten a text that is too long to keep.

    Parameters
    ----------
    words : str
        The text.

    Returns
    -------
    str
        At most `LONGEST` characters.
    """
    return words if len(words) <= LONGEST else words[: LONGEST - 1] + "…"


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


class _Walk:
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

    Notes
    -----
    A way that isn't connected yet is a pair: the block it leaves, and how. Each step takes the ways that lead to it and
    gives back the ways that lead on. ``breaks`` and ``errors`` collect the ways out of a ``switch`` and out of a ``try``. They
    are None when there is no such thing around the statement.
    """

    def __init__(self, node, numbers):
        self.node, self.numbers = node, numbers
        self.blocks, self.lines, self.apart = [], [], False
        labelled = node.parent is not None and node.parent.type == "labeled_statement"
        self.label = text(node.parent.child_by_field_name("label")) if labelled else None

    def run(self):
        """Walk the loop and connect its end to its head."""
        condition = _head(self.node)
        self._block("head", self.node, [], text=condition)
        self.lines[HEAD][1] = self.lines[HEAD][0]
        for block, how in self._statement(self.node.child_by_field_name("body"), [(HEAD, "yes")], None, None):
            self._go([(block, "back" if how == "next" else how)], HEAD)
        if condition not in ("", "true", "1"):
            self._go([(HEAD, "no")], "out")

    def _block(self, kind, node, ways, **more):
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
        self._go(ways, len(self.blocks) - 1)
        return len(self.blocks) - 1

    def _go(self, ways, to):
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

    def _statements(self, nodes, ways, breaks, errors):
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
        for node in nodes:
            if ways and node.type not in NOT_RUN:
                ways = self._statement(node, ways, breaks, errors)
        return ways

    def _statement(self, node, ways, breaks, errors):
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
            return self._statements(node.named_children, ways, breaks, errors)
        if kind == "labeled_statement":
            return self._statement(node.child_by_field_name("body"), ways, breaks, errors)
        if kind == "if_statement":
            return self._if(node, ways, breaks, errors)
        if kind == "switch_statement":
            return self._switch(node, ways, errors)
        if kind == "try_statement":
            return self._try(node, ways, breaks, errors)
        if kind in LOOPS:
            return self._inner_loop(node, ways, errors)
        block = self._step(node, ways)
        if kind in ("return_statement", "throw_statement", "break_statement", "continue_statement"):
            self._leave(node, block, breaks, errors)
            return []
        return [(block, "next")]

    def _step(self, node, ways):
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
            self.blocks[before]["text"] = _cut(f"{self.blocks[before]['text']} {_words(node)}")
            return before
        return self._block("step", node, ways, text=_cut(_words(node)))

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
            self._go([(block, "continue")], HEAD)
        else:
            self._go([(block, kind)], kind if kind in ("return", "throw") else "out")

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
        block = self._block("if", node, ways, text=_short(node.child_by_field_name("condition")))
        self.lines[block][1] = node.child_by_field_name("condition").end_point.row + 1
        yes = self._statement(node.child_by_field_name("consequence"), [(block, "yes")], breaks, errors)
        other = node.child_by_field_name("alternative")
        no = [(block, "no")]
        return yes + (no if other is None else self._statements(other.named_children, no, breaks, errors))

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
        block = self._block("switch", node, ways, text=_short(node.child_by_field_name("value")))
        self.lines[block][1] = node.child_by_field_name("value").end_point.row + 1
        breaks, running, default = [], [], False
        for case in node.child_by_field_name("body").named_children:
            if case.type == "comment":
                continue
            value = case.child_by_field_name("value")
            default = default or value is None
            running = [*running, (block, "default" if value is None else _short(value))]
            running = self._statements(case.children_by_field_name("body"), running, breaks, errors)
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
        block = self._block("try", node, ways)
        self.lines[block][1] = self.lines[block][0]
        handler, last = node.child_by_field_name("handler"), node.child_by_field_name("finalizer")
        caught = errors if handler is None else [(block, "error")]
        ways = self._statements(node.child_by_field_name("body").named_children, [(block, "next")], breaks, caught)
        self.apart = True
        if handler is not None:
            ways = ways + self._statements(handler.child_by_field_name("body").named_children, caught, breaks, errors)
            self.apart = True
        if last is not None:
            ways = self._statements(last.child_by_field_name("body").named_children, ways, breaks, errors)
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
        block = self._block("loop", node, ways, text=_head(node), loop=self.numbers[node.id])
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
