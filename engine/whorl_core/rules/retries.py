"""What the rules about trying again have in common: how each loop with a ``try`` goes on after a failure."""

import re

from ..facts.seen import Clue
from ..facts.syntax import is_awaited, text
from ..facts.variables import FUNCTIONS, within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import LOOPS
from .rule import Hit
from .slow import WEB, chain

ASKED_BY = "WH012a"
"""The rule whose clues hold what `look` sees. The others read the same ones."""

WAITS = re.compile(r"sleep|delay|\bwait|wait(for|ms|time)|pause|timer|backoff|back_off|setTimeout|retry_?after|cooldown", re.I)
"""Words in code that lets time pass."""

RANDOM = re.compile(r"random|jitter", re.I)
"""Words in code that makes a time a little different for everybody."""

LIMITS = re.compile(r"(?<!set)(?<!clear)timeout|signal|deadline|abort|\brace\(", re.I)
"""Words in code that stops waiting for an answer."""

CLOCK = re.compile(r"\bnow\(\)|Date\.now\(|performance\.now\(|hrtime|deadline|aborted|new Date\(", re.I)
"""Words in a condition that ends something after some time, or when somebody stops it."""

STOPS = re.compile(r"\b(this|ref|state)\.\w+|\.current\b", re.I)
"""What a condition reads that other code may set to stop the loop."""

ASKS_A_PERSON = re.compile(r"prompt|askUser|readline|confirm", re.I)
"""Words in code that waits for a person, who may try as often as they like."""

LEAVES = {"return_statement", "throw_statement", "break_statement"}
"""What ends a loop from inside."""


def look(seen):
    """
    Describe each loop that has a ``try`` with a ``catch`` in it.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each loop that isn't over a list: a list of other things to try isn't trying again. Its lines are those of the
        first ``catch``, of the first call that it tries, and of the first that lets time pass, when there is one.
    """
    for function, number, loop in seen.loops:
        tried = _find(loop.child_by_field_name("body"), {"try_statement"})
        tried = next((node for node in tried if _catch(node) is not None), None)
        if loop.type == "for_in_statement" or tried is None:
            continue
        inside = [(at, call) for at, call in seen.calls.get(function, ()) if within(call, loop)]
        body = tried.child_by_field_name("body")
        does = [(at, call) for at, call in inside if within(call, body) and is_awaited(call)]
        does = [(at, call) for at, call in does if not WAITS.search(chain(call)[-1])]
        if not does:
            continue
        code, around = text(loop), text(_function_of(loop))
        waits = next((call for _, call in inside if _lets_time_pass(call)), None)
        web = next((at for at, call in does if WEB.match(chain(call)[0])), None)
        yield Clue(
            function,
            number,
            {
                "capped": _is_capped(loop, seen.variables),
                "waits": waits is not None,
                "stopped": STOPS.search(" ".join(_asked(loop))) is not None,
                "random": RANDOM.search(around) is not None,
                "limited": LIMITS.search(around) is not None,
                "picky": _is_picky(_catch(tried)),
                "ends": _ends(_catch(tried)),
                "same": _is_same(does[0][1], loop, seen.variables),
                "until": _is_until_done(loop, tried),
                "person": ASKS_A_PERSON.search(code) is not None,
                "tries": does[0][0],
                "web": web,
                "calls": [at for at, _ in inside],
            },
            [node.start_point.row + 1 for node in (_catch(tried), does[0][1], waits) if node is not None],
        )


def retries(db):
    """
    List the loops that try again after a failure.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    clues.Kept
        What `look` saw of each.
    """
    for clue in clues(db, ASKED_BY):
        [kind] = db.execute("SELECT kind FROM loops WHERE id = ?", (clue.loop,)).fetchone()
        if (kind == "retry" or (clue.data["until"] and kind != "pagination")) and not clue.data["person"]:
            yield clue


def _lets_time_pass(call):
    """
    Tell whether a call waits for some time.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        True for ``sleep(100)`` and for ``new Promise((done) => setTimeout(done, 100))``.
    """
    name = chain(call)[-1]
    return WAITS.search(name) is not None or (name == "Promise" and "setTimeout" in text(call))


def _find(node, kinds):
    """
    Find the nodes of some kinds in a loop's body, leaving out the loops and functions inside it.

    Parameters
    ----------
    node : tree_sitter.Node
        Where to look.
    kinds : set of str
        The kinds.

    Returns
    -------
    list of tree_sitter.Node
        In the order of the code.
    """
    found, waiting = [], [node]
    while waiting:
        node = waiting.pop()
        if node.type in kinds:
            found.append(node)
        if node.type not in FUNCTIONS and node.type not in LOOPS:
            waiting.extend(reversed(node.named_children))
    return found


def _catch(tried):
    """
    Get the ``catch`` of a ``try``.

    Parameters
    ----------
    tried : tree_sitter.Node
        The ``try``.

    Returns
    -------
    tree_sitter.Node or None
        None when it only has a ``finally``.
    """
    return tried.child_by_field_name("handler")


def _function_of(node):
    """
    Get the code of the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    tree_sitter.Node
        The function, or the whole file.
    """
    while node.parent is not None and node.type not in FUNCTIONS:
        node = node.parent
    return node


def _conditions(loop):
    """
    List what decides whether a loop goes on.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    list of tree_sitter.Node
        Its own condition, and that of each ``if`` that leads out of it or to the next turn.
    """
    head = loop.child_by_field_name("condition")
    asked = [] if head is None else [head]
    for branch in _find(loop.child_by_field_name("body"), {"if_statement"}):
        if _find(branch, {*LEAVES, "continue_statement"}):
            asked.append(branch.child_by_field_name("condition"))
    return asked


def _asked(loop):
    """
    List the code of what decides whether a loop goes on.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    list of str
        The code of each condition, and of the values made in the loop that it reads.
    """
    made = {}
    for line in _find(loop.child_by_field_name("body"), {"variable_declarator"}):
        if line.child_by_field_name("value") is not None:
            made[text(line.child_by_field_name("name"))] = text(line.child_by_field_name("value"))
    asked = []
    for condition in _conditions(loop):
        asked.append(text(condition))
        asked += [made[text(name)] for name in _find(condition, {"identifier"}) if text(name) in made]
    return asked


def _is_capped(loop, variables):
    """
    Tell whether something ends a loop after a number of turns, or after some time.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        Whether what decides if it goes on reads a counter or the clock.
    """
    if any(CLOCK.search(code) for code in _asked(loop)):
        return True
    names = [name for condition in _conditions(loop) for name in _find(condition, {"identifier"})]
    return any(within(place, loop) and _counts(place) for name in names for place in _changes(name, loop, variables))


def _changes(name, loop, variables):
    """
    List where a variable gets another value, also in the last part of a ``for``.

    Parameters
    ----------
    name : tree_sitter.Node
        A place with its name.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    list of tree_sitter.Node
        Its name in each. For a value that is made in the loop, the places where what it is made of gets another value.
    """
    places = variables.written(name)
    made = variables.made_within(name, loop.child_by_field_name("body"))
    if made:  # const last = attempt === max
        for line in _find(loop.child_by_field_name("body"), {"variable_declarator"}):
            value = line.child_by_field_name("value")
            if value is not None and text(line.child_by_field_name("name")) == text(name):
                places += [place for part in _find(value, {"identifier"}) for place in variables.written(part)]
    return places


def _counts(place):
    """
    Tell whether a variable is counted up or down in a place.

    Parameters
    ----------
    place : tree_sitter.Node
        Its name there.

    Returns
    -------
    bool
        True for ``n++``, ``n -= 1`` and ``n = n + 1``.
    """
    parent = place.parent
    if parent.type in ("update_expression", "augmented_assignment_expression"):
        return True
    grows = rf"=\s*{re.escape(text(place))}\s*[-+*]"
    return parent.type == "assignment_expression" and re.search(grows, text(parent)) is not None


def _is_until_done(loop, tried):
    """
    Tell whether a loop goes on until what it tries has worked.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    tried : tree_sitter.Node
        The ``try``.

    Returns
    -------
    bool
        True for ``while (!sent)`` when the ``try`` ends with ``sent = true`` and the ``catch`` doesn't set it.
    """
    head = loop.child_by_field_name("condition")
    lines = tried.child_by_field_name("body").named_children
    if head is None or not lines:
        return False
    works, fails = _sets(lines[-1]), _sets(_catch(tried))
    return any(text(name) in works - fails for name in _find(head, {"identifier"}))


def _sets(node):
    """
    List what some code gives a value.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    set of str
        The code of each place.
    """
    return {text(place.child_by_field_name("left")) for place in _find(node, {"assignment_expression"})}


def _is_same(call, loop, variables):
    """
    Tell whether every turn tries the same thing.

    Parameters
    ----------
    call : tree_sitter.Node
        The call that is tried.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        False when what it is given changes, as with another name for a copy each time.
    """
    return all(variables.same_every_turn(name, loop, inside=False) for name in _find(call, {"identifier"}))


def _ends(catch):
    """
    Tell whether a ``catch`` ends by leaving the loop, so that only a branch in it goes on.

    Parameters
    ----------
    catch : tree_sitter.Node
        The ``catch``.

    Returns
    -------
    bool
        Whether the last thing in it is a ``throw``, a ``return`` or a ``break``.
    """
    does = [part for part in catch.child_by_field_name("body").named_children if part.type != "comment"]
    return bool(does) and does[-1].type in LEAVES


def _is_picky(catch):
    """
    Tell whether a ``catch`` only goes on after one kind of error. Trying at once may be the right answer to that one.

    Parameters
    ----------
    catch : tree_sitter.Node
        The ``catch``.

    Returns
    -------
    bool
        True for ``if (!isTaken(error)) throw error``, and when the ``catch`` ends by leaving.
    """
    if _ends(catch):
        return True
    for branch in _find(catch.child_by_field_name("body"), {"if_statement"}):
        condition, other = text(branch.child_by_field_name("condition")), branch.child_by_field_name("alternative")
        if other is not None and _find(other, LEAVES):
            return True
        if _find(branch.child_by_field_name("consequence"), LEAVES) and re.search(r"!\s*[\w(]|!==?", condition):
            return True
    return False


def retry_hit(db, clue, line, problem, why, confidence="high"):
    """
    Show a loop that tries again, and what is missing.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    clue : clues.Kept
        The loop, from `retries`.
    line : int
        The line to look at first.
    problem : str
        What is missing, in a few words.
    why : list of str
        The facts that matched.
    confidence : str, optional
        As in `rule.Hit`.

    Returns
    -------
    rule.Hit
        The hit.
    """
    picture = draw_loop(db, clue.loop)
    head, caught, tried = picture["nodes"][1], clue.lines[0], clue.lines[1]
    [name] = db.execute("SELECT name FROM calls WHERE caller = ? AND number = ?", (clue.node, clue.data["tries"])).fetchone()
    path = [(box_at(picture, tried)["id"], f"tries {name}"), (box_at(picture, caught)["id"], "fails, and the error is caught")]
    path.append((head["id"], f"tries again: {problem}"))
    marks = [{"line": line, "kind": "cause", "step": 3, "note": problem}]
    marks.append({"line": tried, "kind": "effect", "step": 1, "note": "tried again"})
    return Hit(picture, path, why, marks, confidence)
