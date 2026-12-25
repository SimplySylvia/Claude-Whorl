"""WH036: a branch that gives a value for the statuses of a type, but not for all of them."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .states import choices, declared, named

ENOUGH = 3
"""How many statuses a branch has to name. With two, it more likely picks those it cares about."""

NO_STATUS = re.compile(r"\W(unknown|none|other|unspecified|default|invalid)\W*$", re.I)
"""Names for something that isn't a status yet, which a branch may well pass over."""

LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement"}
"""Code that goes on after a branch in it."""


def _look(seen):
    """
    Find branches over the names of a type, and the types.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each type: its name and the names it gives. And one for each branch that has nothing for the rest and leaves
        without a value then: what it looks at, the names it has, and the types its code gives.
    """
    for name, gives, line in declared(seen.root):
        yield Clue("<file>", None, {"type": name, "gives": gives}, [line])
    stated = None
    for function, node in seen.functions:
        for branch in _branches(node):
            on, has = _cases(branch)
            if on is None or len(has) < ENOUGH:
                continue
            lost, promised = _lost(branch, node)
            if lost is None:
                continue
            stated = _stated(seen.root) if stated is None else stated
            data = {"on": text(on), "has": has, "types": _types(on, stated), "said": _said(node, has), "lost": lost}
            data["promised"] = promised
            yield Clue(function, None, data, [branch.start_point.row + 1])


def _branches(function):
    """
    Find the branches of a function that may pass over what they don't name.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tree_sitter.Node
        Each ``switch``, and each ``if`` that isn't the ``else`` of another.
    """
    waiting = [function]
    while waiting:
        node = waiting.pop()
        if node.type == "switch_statement" or (node.type == "if_statement" and node.parent.type != "else_clause"):
            yield node
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def _cases(branch):
    """
    Read a branch.

    Parameters
    ----------
    branch : tree_sitter.Node
        A ``switch`` or an ``if``.

    Returns
    -------
    tree_sitter.Node or None
        What it looks at. None when it has something for the rest, or isn't about names.
    list of str
        The names it has.
    """
    pairs, node = [], branch
    if branch.type == "switch_statement":
        on = unwrapped(branch.child_by_field_name("value"))
        for case in branch.child_by_field_name("body").named_children:
            if case.type == "switch_default":
                return None, []
            if case.type == "switch_case":
                pairs.append((on, named(case.child_by_field_name("value"))))
    while node is not None and node.type == "if_statement":
        pairs += _compared(unwrapped(node.child_by_field_name("condition")))
        rest = node.child_by_field_name("alternative")
        node = None if rest is None else rest.named_children[0]
    if node is not None and node != branch or not pairs:
        return None, []
    if any(on is None or name is None or text(on) != text(pairs[0][0]) for on, name in pairs):
        return None, []
    return pairs[0][0], list(dict.fromkeys(name for _, name in pairs))


def _compared(condition):
    """
    Read a condition as a look at names.

    Parameters
    ----------
    condition : tree_sitter.Node
        The condition.

    Returns
    -------
    list of tuple of (tree_sitter.Node or None, str or None)
        What it looks at and the name, for each ``===`` in it. A pair of None when it is about something else too.
    """
    if condition.type != "binary_expression":
        return [(None, None)]
    left, right = condition.child_by_field_name("left"), condition.child_by_field_name("right")
    operator = text(condition.child_by_field_name("operator"))
    if operator == "||":
        return [*_compared(unwrapped(left)), *_compared(unwrapped(right))]
    return [(unwrapped(left), named(right))] if operator in ("===", "==") else [(None, None)]


def _arms(branch):
    """
    List what a branch does for each name.

    Parameters
    ----------
    branch : tree_sitter.Node
        A ``switch`` or an ``if``.

    Yields
    ------
    list of tree_sitter.Node
        The statements. Cases that share their code are one.
    """
    if branch.type == "switch_statement":
        found = [case.named_children[1:] for case in branch.child_by_field_name("body").named_children if case.type == "switch_case"]
    else:
        found = []
        while branch is not None and branch.type == "if_statement":
            found.append([branch.child_by_field_name("consequence")])
            rest = branch.child_by_field_name("alternative")
            branch = None if rest is None else rest.named_children[0]
    for arm in found:
        arm = [part for part in arm if part.type != "comment"]
        if arm and arm[0].type == "statement_block":
            arm = [part for part in arm[0].named_children if part.type != "comment"] + arm[1:]
        if arm:
            yield arm


def _lost(branch, function):
    """
    Tell what is missing after a branch that took no case.

    Parameters
    ----------
    branch : tree_sitter.Node
        The branch.
    function : tree_sitter.Node
        The function it is in.

    Returns
    -------
    str or None
        The variable that every case gives a value, or an empty text when every case returns one. None when nothing is missing.
    bool
        Whether the code says that there is always a value. TypeScript checks that itself then, if it knows the value's type.
    """
    arms = list(_arms(branch))
    if len(arms) < 2:
        return None, False
    ends = [arm[-1] for arm in arms]
    if all(end.type == "throw_statement" or (end.type == "return_statement" and end.named_children) for end in ends):
        kind = function.child_by_field_name("return_type")
        says = "" if kind is None else text(kind)
        if any(end.type == "return_statement" for end in ends) and "void" not in says and _is_last(branch, function):
            return "", says != "" and "undefined" not in says
        return None, False
    given = set.intersection(*({text(name) for name in _given(arm)} for arm in arms))
    before = branch.prev_named_sibling
    while before is not None and before.type in ("lexical_declaration", "comment"):
        for part in before.named_children:
            if part.type == "variable_declarator" and part.child_by_field_name("value") is None:
                if text(part.child_by_field_name("name")) in given:
                    says = part.child_by_field_name("type")
                    return text(part.child_by_field_name("name")), says is not None and "undefined" not in text(says)
        before = before.prev_named_sibling
    return None, False


def _given(arm):
    """
    List what the statements of a case give a value.

    Parameters
    ----------
    arm : list of tree_sitter.Node
        The statements.

    Yields
    ------
    tree_sitter.Node
        The left side of each ``=``.
    """
    for part in arm:
        if part.type == "expression_statement" and part.named_children[0].type == "assignment_expression":
            yield part.named_children[0].child_by_field_name("left")


def _is_last(branch, function):
    """
    Tell whether a function ends when a branch in it takes no case.

    Parameters
    ----------
    branch : tree_sitter.Node
        The branch.
    function : tree_sitter.Node
        The function.

    Returns
    -------
    bool
        Whether no code follows, in the branch's block and those around it.
    """
    node = branch
    while node != function and node is not None:
        after = node.next_named_sibling
        while after is not None and after.type in ("comment", "function_declaration", "else_clause", "catch_clause"):
            after = after.next_named_sibling
        if after is not None or node.type in LOOPS or node.type in ("switch_case", "program"):
            return False
        node = node.parent
    return True


def _stated(root):
    """
    List what a file says about the types of its values.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Returns
    -------
    dict of str to list of tree_sitter.Node
        The types, by the name of a parameter, a variable, or a field.
    """
    found, waiting = {}, [root]
    while waiting:
        node = waiting.pop()
        waiting.extend(reversed(node.named_children))
        kind = node.child_by_field_name("type")
        name = node.child_by_field_name("name") or node.child_by_field_name("pattern")
        if kind is not None and kind.type == "type_annotation" and name is not None:
            found.setdefault(text(name), []).append(kind)
    return found


def _types(on, stated):
    """
    Find the types that the code gives the value of a branch.

    Parameters
    ----------
    on : tree_sitter.Node
        What the branch looks at.
    stated : dict of str to list of tree_sitter.Node
        As `_stated` gives it.

    Returns
    -------
    list of str or list of list of str
        Names of types, or the names that a type written in place gives.
    """
    found = []
    for kind in stated.get(re.split(r"\W+", text(on))[-1], ()):
        inside = choices(kind)
        if inside:
            found.append(inside)
            continue
        parts = kind.named_children[0]
        parts = parts.named_children if parts.type == "union_type" else [parts]
        found += [text(part) for part in parts if part.type == "type_identifier"]
    return found


def _said(function, has):
    """
    List the other names that a function has to do with.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.
    has : list of str
        The names of the branch.

    Returns
    -------
    list of str
        Every text and member in it that isn't one of them.
    """
    code = text(function)
    if has[0].startswith('"'):
        found = {f'"{word}"' for word in re.findall(r"""["'`]([^"'`\n]{1,60})["'`]""", code)}
    else:
        found = set(re.findall(rf"\b{re.escape(has[0].partition('.')[0])}\.\w+", code))
    return sorted(found - set(has))


def _hits(db):
    """
    Show each branch that forgets a status.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each branch.
    """
    seen, types = clues(db, "WH036"), {}
    for clue in seen:
        if "type" in clue.data:
            types.setdefault(clue.data["type"], []).append((clue.file, clue.data["gives"], clue.lines[0]))
    for clue in seen:
        found = None if "type" in clue.data else _match(clue, types)
        if found is None:
            continue
        name, gives, place = found
        has, line, on = clue.data["has"], clue.lines[0], clue.data["on"]
        left = [state for state in gives if state not in has]
        if not left or len(left) > len(has) or set(left) & set(clue.data["said"]) or all(NO_STATUS.search(state) for state in left):
            continue
        picture, lost = function_picture(db, clue.node), clue.data["lost"]
        shown = ", ".join(left[:4]) + (f" and {len(left) - 4} more" if len(left) > 4 else "")
        ends = f"{lost} is never given a value" if lost else "the function ends without a value"
        why = [
            f"{name} has {len(gives)} values ({place}). The branch on L{line} names {len(has)} of them.",
            f"For {shown}, {ends}. Every other case gives one.",
        ]
        marks = [{"line": line, "kind": "cause", "step": 1, "note": f"has nothing for {shown}"}]
        yield Hit(picture, [(call_box(picture, line)["id"], f"{on} is {shown}: {ends} (L{line})")], why, marks)


def _match(clue, types):
    """
    Find the type that a branch is about.

    Parameters
    ----------
    clue : clues.Kept
        The branch.
    types : dict of str to list of tuple of (str, list of str or str, int)
        The file, the names and the line of each type, by its name.

    Returns
    -------
    tuple of (str, list of str, str) or None
        The type's name, the names it gives, and where it is. None when no type has all the names of the branch, or two that
        differ do. And None when the code says there is always a value, but not the type of what it looks at: TypeScript may know
        that the rest can't come.
    """
    has, stated = clue.data["has"], clue.data["types"]
    found = [(clue.data["on"], kind, f"{clue.file}, written in place") for kind in stated if isinstance(kind, list)]
    names = [kind for kind in stated if isinstance(kind, str)]
    if not has[0].startswith('"') and (not clue.data["promised"] or has[0].partition(".")[0] in names):
        names = [has[0].partition(".")[0]]
    for name in names:
        found += _places(name, clue.file, types)
    known = any(len(one[1]) > 1 for one in found)
    found = [one for one in found if set(has) <= set(one[1])]
    if not known and not clue.data["promised"]:
        found = [one for name in sorted(types) for one in _places(name, clue.file, types) if set(has) <= set(one[1])]
    return found[0] if found and all(set(one[1]) == set(found[0][1]) for one in found) else None


def _places(name, file, types):
    """
    Find where a type is written.

    Parameters
    ----------
    name : str
        The type's name.
    file : str
        The file that uses it. A type of its own comes before those of other files.
    types : dict of str to list of tuple of (str, list of str or str, int)
        As in `_match`.

    Yields
    ------
    tuple of (str, list of str, str)
        The type's name, the names it gives, and where it is.
    """
    places = types.get(name, ())
    for where, gives, line in [place for place in places if place[0] == file] or places:
        if isinstance(gives, list):
            yield name, gives, f"{where}:{line}"
            continue
        constants = types.get(gives, ())
        for _, inside, _ in [place for place in constants if place[0] == where] or constants:
            if isinstance(inside, list):
                yield name, inside, f"{where}:{line}"


RULE = Rule(
    "WH036",
    "Branch that forgets a status",
    "med",
    (
        "The ones left out may never get there.",
        "Finds the type by its name, or by the names in the branch. Another one may be meant.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
