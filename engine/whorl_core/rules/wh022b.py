"""WH022b: questions that are asked one after the other, though none needs the answer before it. Off by default."""

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from .boxes import call_box, function_picture
from .clues import clues
from .effects import own_parts
from .promises import shares_a_line
from .rule import Hit, Rule
from .slow import chain, outside


def _look(seen):
    """
    Find lines next to each other that each wait for an answer.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each row of such lines, with the names of what they call.
    """
    for function, node in seen.functions:
        if node.child_by_field_name("body") is None:
            continue
        for block in own_parts(node, {"statement_block"}):
            row, made = [], set()
            for line in [*(part for part in block.named_children if part.type != "comment"), None]:
                asks = None if line is None else _asks(line)
                if asks is None or made & _names(line):
                    if len(row) > 1:
                        data = {"calls": [".".join(chain(call)) for call in row]}
                        yield Clue(function, None, data, [call.start_point.row + 1 for call in row])
                    row, made = [], set()
                if asks is not None:
                    row.append(asks)
                    made |= _names(line.named_children[0].child_by_field_name("name"))


def _asks(line):
    """
    Read a line as a question to something outside the program.

    Parameters
    ----------
    line : tree_sitter.Node
        The line.

    Returns
    -------
    tree_sitter.Node or None
        The call in ``const user = await prisma.user.findFirst(…)``. None for any other line.
    """
    made = [part for part in line.named_children if part.type == "variable_declarator"]
    if line.type != "lexical_declaration" or len(made) != 1:
        return None
    value = made[0].child_by_field_name("value")
    value = None if value is None else unwrapped(value)
    if value is None or value.type != "await_expression":
        return None
    call = unwrapped(value.named_children[0])
    if call.type != "call_expression" or outside(call) != "asks" or shares_a_line(chain(call)):
        return None
    return call


def _names(node):
    """
    List the names in some code.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    set of str
        Every name of a variable in it.
    """
    found, waiting = set(), [node]
    while waiting:
        node = waiting.pop()
        waiting.extend(node.named_children)
        if node.type in ("identifier", "shorthand_property_identifier", "shorthand_property_identifier_pattern"):
            found.add(text(node))
    return found


def _hits(db):
    """
    Show each row of questions.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each.
    """
    for clue in clues(db, "WH022b"):
        picture, lines = function_picture(db, clue.node), clue.lines
        calls = zip(clue.data["calls"], lines, strict=True)
        path = [(call_box(picture, line)["id"], f"waits for {name}") for name, line in calls]
        marks = [{"line": lines[1], "kind": "cause", "step": 2, "note": "doesn't need the answer before it"}]
        marks.append({"line": lines[0], "kind": "effect", "step": 1})
        why = [f"The {len(lines)} questions from L{lines[0]} wait for each other, and none uses the answer of one before it."]
        yield Hit(picture, path, why, marks)


RULE = Rule(
    "WH022b",
    "Questions that wait for each other without need",
    "info",
    (
        "The order may matter, as when the first one checks what the second one may see.",
        "They may all be fast, and then waiting for each is easier to read.",
    ),
    _hits,
    on=False,
    look=_look,
)
"""The rule."""
