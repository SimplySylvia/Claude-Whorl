"""Break a Python loop into blocks, with the walk that TypeScript loops go through."""

import re

from ..blocks import HEAD, Walk, cut, words
from ..syntax import text

LEAVES = {"return_statement": "return", "raise_statement": "throw", "break_statement": "break", "continue_statement": "continue"}
"""Statements that jump, and what the facts call each way."""

ALL_ERRORS = ("Exception", "BaseException")
"""What an ``except`` names to catch everything."""

APART = ("function_definition", "class_definition", "decorated_definition", "lambda")
"""Code that doesn't run where it stands."""


STOPS_ERRORS = re.compile(r"\b(suppress|raises|assertRaises\w*)\(")
"""What a ``with`` opens so that an error inside doesn't go on. The code after it runs all the same."""


class PythonWalk(Walk):
    """
    One walk through a Python loop's body.

    An ``else`` of a loop isn't in it: it runs once, after the last turn.
    """

    not_run = ("comment", "pass_statement", "global_statement", "nonlocal_statement", *APART)
    silent = (*not_run, "break_statement", "raise_statement")

    def run(self):
        """
        Walk the loop and connect its end to its head.

        Notes
        -----
        A loop that only an error ends is common in Python: the code reads until ``StopIteration`` or ``queue.Empty``. So when a
        ``try`` around an endless loop catches something, that is a way out. An ``await`` in it is one too: it raises an error when
        the task is cancelled, which is how such a loop is stopped.
        """
        super().run()
        condition = self.node.child_by_field_name("condition")
        if condition is not None and self.always(condition):
            if _awaits(self.node):
                self.go([(HEAD, "cancelled")], "throw")
            elif _caught_outside(self.node):
                self.go([(HEAD, "error")], "throw")

    def head(self, node):
        """
        Write what decides whether a loop goes round again.

        Parameters
        ----------
        node : tree_sitter.Node
            The loop.

        Returns
        -------
        str
            Its condition, or ``order in orders``.
        """
        if node.type == "while_statement":
            return self.short(node.child_by_field_name("condition"))
        return " in ".join(self.short(node.child_by_field_name(side)) for side in ("left", "right"))

    @staticmethod
    def always(condition):
        """
        Tell what a condition always says.

        Parameters
        ----------
        condition : tree_sitter.Node
            The condition.

        Returns
        -------
        bool or None
            None when it can say both. Only values written in the condition itself count.
        """
        while condition.type == "parenthesized_expression" and condition.named_children:
            condition = condition.named_children[0]
        if condition.type in ("true", "false", "none"):
            return condition.type == "true"
        if condition.type == "integer":
            return text(condition) != "0"
        if condition.type == "not_operator":
            said = PythonWalk.always(condition.child_by_field_name("argument"))
            return None if said is None else not said
        if condition.type == "boolean_operator":
            settles = text(condition.child_by_field_name("operator")) == "or"
            sides = [PythonWalk.always(condition.child_by_field_name(side)) for side in ("left", "right")]
            if settles in sides:
                return settles
            return not settles if sides == [not settles, not settles] else None
        return None

    def would_run(self, node):
        """
        Tell whether a statement would do something if anything led to it.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.

        Returns
        -------
        bool
            False for a text that stands alone, which is a comment, and for ``yield`` after a ``return``, which makes a function a
            generator.
        """
        if node.type == "expression_statement" and node.named_children[0].type in ("string", "yield", "ellipsis"):
            return False
        return node.type not in self.silent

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
            As in `Walk`.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        kind = node.type
        if kind in self.not_run:
            return ways
        if kind == "block":
            return self.statements(node.named_children, ways, breaks, errors)
        if kind == "with_statement":
            opened, inside = node.child_by_field_name("body").prev_named_sibling, node.child_by_field_name("body").named_children
            block = self.step(opened, ways)
            if not STOPS_ERRORS.search(text(opened)):
                return self.statements(inside, [(block, "next")], breaks, errors)
            raised = []
            ways = self.statements(inside, [(block, "next")], breaks, raised)
            self.apart = True
            return [*ways, (block, "error"), *raised]
        inside = {
            "if_statement": self._if, "match_statement": self._match, "try_statement": self._try,
            "for_statement": self._inner_loop, "while_statement": self._inner_loop,
        }.get(kind)  # fmt: skip
        if inside is not None:
            return inside(node, ways, breaks, errors)
        block = self.step(node, ways)
        if kind in LEAVES:
            self._leave(LEAVES[kind], block, breaks, errors)
            return []
        return [(block, "next")]

    def _leave(self, how, block, breaks, errors):
        """
        Connect a statement that jumps.

        Parameters
        ----------
        how : str
            One of `LEAVES`.
        block : int
            The block it ends.
        breaks, errors : list or None
            As in `Walk`.
        """
        if how == "throw" and errors is not None:
            errors.append((block, "throw"))
        elif how == "continue":
            self.go([(block, how)], 0)
        else:
            self.go([(block, how)], "out" if how == "break" else how)

    def _if(self, node, ways, breaks, errors):
        """
        Walk an ``if`` with each ``elif`` and its ``else``.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in `Walk`.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on from all sides.
        """
        found = []
        for part in (node, *node.children_by_field_name("alternative")):
            condition = part.child_by_field_name("condition")
            if condition is None:
                return found + self.statement(part.child_by_field_name("body"), ways, breaks, errors)
            block, then = self.block("if", part, ways, text=self.short(condition)), part.child_by_field_name("consequence")
            self.lines[block][1] = condition.end_point.row + 1
            if self.always(condition) is False:
                self.never(self.blocks[block]["text"], condition, then, then)
            found += self.statement(then, [(block, "yes")], breaks, errors)
            ways = [(block, "no")]
        return found + ways

    def _match(self, node, ways, breaks, errors):
        """
        Walk a ``match``. One case never runs on into the next.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in `Walk`.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        subject = node.child_by_field_name("subject")
        block = self.block("switch", node, ways, text=self.short(subject))
        self.lines[block][1] = subject.end_point.row + 1
        found, default = [], False
        for case in node.child_by_field_name("body").named_children:
            if case.type != "case_clause":
                continue
            asked = " ".join(words(part) for part in case.named_children if part.type in ("case_pattern", "if_clause"))
            default = default or asked == "_"
            how = "default" if asked == "_" else cut(asked)
            found += self.statement(case.child_by_field_name("consequence"), [(block, how)], breaks, errors)
        return found + ([] if default else [(block, "no")])

    def _try(self, node, ways, breaks, errors):
        """
        Walk a ``try``. Anything in it may fail, so one way leads from its start to each ``except``.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in `Walk`.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on.
        """
        block = self.block("try", node, ways)
        self.lines[block][1] = self.lines[block][0]
        clauses = {}
        for part in node.named_children:
            clauses.setdefault(part.type, []).append(part)
        handlers, raised = clauses.get("except_clause", []), []
        body = [*node.child_by_field_name("body").named_children, *_body(clauses.get("else_clause"))]
        ways = self.statements(body, [(block, "next")], breaks, raised if handlers else errors)
        self.apart = True
        for handler in handlers:
            ways = ways + self.statements(_body([handler]), [(block, "error"), *raised], breaks, errors)
            self.apart = True
        if handlers and raised and not any(map(_catches_all, handlers)):
            errors.extend(raised) if errors is not None else self.go(raised, "throw")
        if "finally_clause" in clauses:
            ways = self.statements(_body(clauses["finally_clause"]), ways, breaks, errors)
            self.apart = True
        return ways

    def _inner_loop(self, node, ways, breaks, errors):
        """
        Make one block of a loop inside this one, with the ways it can leave both.

        Parameters
        ----------
        node : tree_sitter.Node
            The inner loop.
        ways : list of tuple of (int, str)
            The ways that lead to it.
        breaks, errors : list or None
            As in `Walk`.

        Returns
        -------
        list of tuple of (int, str)
            The ways that lead on when it ends.
        """
        block = self.block("loop", node, ways, text=self.head(node), loop=self.numbers[node.id])
        self.lines[block][1] = node.child_by_field_name("body").end_point.row + 1
        found, waiting = set(), [node.child_by_field_name("body")]
        while waiting:
            part = waiting.pop()
            if part.type in ("return_statement", "raise_statement"):
                found.add(LEAVES[part.type])
            elif part.type not in APART:
                waiting.extend(part.named_children)
        for how in sorted(found):
            self._leave(how, block, None, errors)
        after = node.child_by_field_name("alternative")
        return [(block, "next")] if after is None else self.statement(after.child_by_field_name("body"), [(block, "next")], breaks, errors)


def _awaits(node):
    """
    Tell whether a loop waits for something in its own function.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        True with an ``await``, an ``async for`` or an ``async with`` in it.
    """
    waiting = [node]
    while waiting:
        part = waiting.pop()
        if part.type in ("await", "async"):
            return True
        if part.type not in APART:
            waiting.extend(part.children)
    return False


def _caught_outside(node):
    """
    Tell whether the function catches errors of a loop, outside it.

    Parameters
    ----------
    node : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        True inside the body of a ``try`` with an ``except``, or of a ``with`` that stops errors.
    """
    while node.parent is not None and node.parent.type not in APART:
        inner, node = node, node.parent
        if node.type == "try_statement" and inner == node.child_by_field_name("body"):
            if any(part.type == "except_clause" for part in node.named_children):
                return True
        if node.type == "with_statement" and STOPS_ERRORS.search(text(node.child_by_field_name("body").prev_named_sibling)):
            return True
    return False


def _body(clauses):
    """
    List the statements in a part of a ``try``.

    Parameters
    ----------
    clauses : list of tree_sitter.Node or None
        The part, which there is one of at most.

    Returns
    -------
    list of tree_sitter.Node
        The statements.
    """
    found = [part for clause in clauses or () for part in clause.named_children if part.type == "block"]
    return [statement for block in found for statement in block.named_children]


def _catches_all(handler):
    """
    Tell whether an ``except`` catches every error.

    Parameters
    ----------
    handler : tree_sitter.Node
        The clause.

    Returns
    -------
    bool
        Whether it names no error, or the one that all others are.
    """
    named = [part for part in handler.named_children if part.type not in ("block", "comment")]
    return not named or any(name in ALL_ERRORS for name in text(named[0]).replace("(", " ").replace(",", " ").replace(")", " ").split())
