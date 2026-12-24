"""WH018: an effect that sets the very value that makes it run again."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .effects import effect_of
from .lists import LOOPS
from .rule import Hit, Rule
from .slow import chain

BRANCHES = {"if_statement", "ternary_expression", "switch_statement", "catch_clause", *LOOPS}
"""Code that may not run, so that a value may be left as it is."""

COPIES = re.compile(r"^(map|filter|concat|slice|flat|flatMap|toSorted|toReversed|entries|keys|values|fromEntries|parse|from)$")
"""Names of calls that give back a new list or object each time."""

NEW = {"array", "object", "new_expression"}
"""Code that makes something new each time it runs, which React then takes for a change."""

MADE = {
    "counted": "The new value on L{line} is worked out from the last one, so it is never the same.",
    "new": "The new value on L{line} is a new list or object each time, and React takes that for a change.",
    "answer": "The new value on L{line} comes from outside, and an object from there is a new one each time.",
}
"""Why the value is another one each time, by what `_how` says."""


def _look(seen):
    """
    Find effects that change what they wait on, each time they run.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each value: its name, how it becomes another one, and whether the effect has a list at all. The lines are
        the effect's and the one that sets the value.
    """
    setters = _setters(seen.root)
    if not setters:
        return
    for function, _ in seen.functions:
        for _, call in seen.calls.get(function, ()):
            effect = effect_of(call)
            if effect is None or (effect.waits_on is not None and effect.waits_on.type != "array"):
                continue
            waits = None if effect.waits_on is None else effect.waits_on.named_children
            for change in _always_runs(effect.run):
                called = change.child_by_field_name("function")
                pair = next((pair for pair in setters if seen.variables.same(pair[1], called)), None)
                if pair is None:
                    continue
                how = _how(change, pair[0])
                if how is not None and (waits is None or any(seen.variables.same(part, pair[0]) for part in waits)):
                    data = {"value": text(pair[0]), "set": text(called), "how": how, "list": effect.waits_on is not None}
                    yield Clue(function, None, data, [call.start_point.row + 1, change.start_point.row + 1])


def _setters(root):
    """
    List the state of the components in a file.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Returns
    -------
    list of tuple of (tree_sitter.Node, tree_sitter.Node)
        The name of each value, and of what sets it, from ``const [open, setOpen] = useState(false)``.
    """
    found, waiting = [], [root]
    while waiting:
        node = waiting.pop()
        waiting.extend(reversed(node.named_children))
        if node.type != "variable_declarator":
            continue
        pattern, value = node.child_by_field_name("name"), node.child_by_field_name("value")
        if pattern.type != "array_pattern" or value is None or value.type != "call_expression":
            continue
        names = pattern.named_children
        if chain(value)[-1] == "useState" and [name.type for name in names] == ["identifier", "identifier"]:
            found.append(tuple(names))
    return found


def _always_runs(run):
    """
    List the calls that an effect makes every time.

    Parameters
    ----------
    run : tree_sitter.Node
        The function that it runs.

    Returns
    -------
    list of tree_sitter.Node
        In the order of the code. Nothing after a ``return`` in a branch counts. What happens after a ``then``, or in a
        function that the effect makes and calls itself, does.
    """
    found, made, waiting = [], {}, [run.child_by_field_name("body")]
    while waiting:
        node = waiting.pop()
        if node.type in BRANCHES:
            if _leaves(node):
                break
            continue
        if node.type == "binary_expression" and text(node.child_by_field_name("operator")) in ("&&", "||", "??"):
            waiting.append(node.named_children[0])
            continue
        if node.type in FUNCTIONS:
            _keep(node, made)
            continue
        if node.type == "call_expression":
            called = node.child_by_field_name("function")
            found.append(node)
            inner = unwrapped(called)
            if inner.type in ("arrow_function", "function_expression"):
                waiting.append(inner.child_by_field_name("body"))
            elif text(called) in made:
                waiting.append(made.pop(text(called)))
            elif chain(node)[-1] == "then":
                handed = node.child_by_field_name("arguments").named_children[:1]
                waiting += [part.child_by_field_name("body") for part in handed if part.type in FUNCTIONS]
        waiting.extend(reversed(node.named_children))
    return found


def _keep(function, made):
    """
    Remember a function that an effect makes, by its name.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.
    made : dict of str to tree_sitter.Node
        The body of each. This adds to it.
    """
    named = function if function.type == "function_declaration" else function.parent
    if named.type in ("function_declaration", "variable_declarator"):
        made[text(named.child_by_field_name("name"))] = function.child_by_field_name("body")


def _leaves(branch):
    """
    Tell whether a branch may end the function it is in.

    Parameters
    ----------
    branch : tree_sitter.Node
        The branch.

    Returns
    -------
    bool
        Whether there is a ``return`` or a ``throw`` in it.
    """
    waiting = [branch]
    while waiting:
        node = waiting.pop()
        if node.type in ("return_statement", "throw_statement"):
            return True
        if node.type not in FUNCTIONS:
            waiting.extend(node.named_children)
    return False


def _how(change, value):
    """
    Tell how a call makes a value another one each time.

    Parameters
    ----------
    change : tree_sitter.Node
        The call, such as ``setCount(count + 1)``.
    value : tree_sitter.Node
        The name of the value.

    Returns
    -------
    str or None
        ``counted`` when it is worked out from the last one, ``new`` for a new list or object, ``answer`` for what comes back
        from outside. None when it may stay the same, as with ``setOpen(false)``.
    """
    given = change.child_by_field_name("arguments").named_children
    if not given:
        return None
    node, last = unwrapped(given[0]), text(value)
    if node.type == "arrow_function":
        names = re.findall(r"\w+", text(node.child_by_field_name("parameter") or node.child_by_field_name("parameters")))
        node, last = unwrapped(node.child_by_field_name("body")), names[0] if names else ""
        if node.type == "statement_block":
            return None
    if node.type in ("binary_expression", "template_string", "unary_expression"):
        used = re.search(rf"\b{re.escape(last)}\b", text(node)) if last else None
        steps = node.type != "binary_expression" or text(node.child_by_field_name("operator")) in ("+", "-", "*")
        return "counted" if used and steps and "%" not in text(node) else None
    if node.type in NEW:
        return "new"
    if node.type == "await_expression":
        return "answer"
    if node.type == "call_expression" and COPIES.match(chain(node)[-1]) and len(chain(node)) > 1:
        return "new"
    return None


def _hits(db):
    """
    Show each effect.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each value that it sets.
    """
    for clue in clues(db, "WH018"):
        effect, line = clue.lines
        value, setter = clue.data["value"], clue.data["set"]
        picture = function_picture(db, clue.node)
        start, change = (call_box(picture, at)["id"] for at in (effect, line))
        again = f"waits on {value}, so it runs again" if clue.data["list"] else "has no list of values, so it runs again"
        path = [(start, "the effect runs"), (change, f"{setter} (L{line})"), (start, again)]
        marks = [{"line": line, "kind": "cause", "step": 2, "note": f"changes {value} each time"}]
        marks.append({"line": effect, "kind": "effect", "step": 3, "note": "runs again"})
        why = [f"The effect on L{effect} {again} after every change of {value}.", MADE[clue.data["how"]].format(line=line)]
        why.append("No branch in the effect stands before it.")
        yield Hit(picture, path, why, marks)


RULE = Rule(
    "WH018",
    "Effect that sets what makes it run again",
    "high",
    ("The component may be gone before it runs again.",),
    _hits,
    look=_look,
)
"""The rule."""
