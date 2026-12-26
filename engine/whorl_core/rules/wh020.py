"""WH020: retries on top of retries."""

from ..entries.texts import Texts
from .boxes import call_box, function_picture
from .layers import Layers, tries_of
from .retries import look
from .rule import Hit, Rule
from .tries import look_at_tries

MOST = 10
"""How many tries in all are still fine."""


NAMED = 4
"""How many functions between two layers to name."""


def _look(seen):
    """
    Find what tries again.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        As `tries.look_at_tries` notes it.
    """
    yield from look_at_tries(seen, Texts(seen), list(look(seen)))


def _hits(db):
    """
    Find the places where the tries of several layers multiply.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each place that is tried too often, with the way there that makes the most tries.
    """
    ways = {}
    for stack in Layers(db, "WH020").stacks():
        if tries_of(stack) > MOST >= tries_of(stack[1:]):
            ways.setdefault(tuple(layer for layer, _ in stack[1:]), []).append(stack)
    for below in sorted(ways, key=lambda layers: (layers[-1].file, layers[-1].line, layers)):
        stacks = sorted(ways[below], key=lambda stack: (-tries_of(stack), stack[0][0]))
        yield _hit(db, stacks[0], len(stacks) - 1)


def _hit(db, stack, others):
    """
    Describe one stack of retries.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    stack : list of tuple of (layers.Layer, list of str)
        The layers, from the outermost one.
    others : int
        How many other ways lead to the same place with too many tries.

    Returns
    -------
    rule.Hit
        The hit, on the picture of the function with the innermost layer.
    """
    layers = [layer for layer, _ in stack]
    last, sure = layers[-1], all(layer.sure for layer in layers)
    picture, least = function_picture(db, last.node), "" if sure else "at least "
    box, path, why, marks = call_box(picture, last.line)["id"], [], [], []
    for step, (layer, way) in enumerate(stack, 1):
        often = f"{layer.times} times" if layer.sure else f"at least {layer.times} times"
        what = f"the queue {layer.name} tries a job {often}" if layer.kind == "queue" else f"{layer.name} tries {often}"
        path.append((box, f"{what} ({layer.file}:{layer.line})"))
        why.append(f"{what.replace('the queue', 'The queue', 1)}{_through(db, way)} ({layer.file}:{layer.line}).")
        marks.append({"file": layer.file, "line": layer.line, "kind": "cause", "step": step, "note": f"tries {often}"})
    total = " × ".join(str(layer.times) for layer in layers)
    why.append(f"When it keeps failing, that makes {total} = {least}{tries_of(stack)} tries, each with its own wait.")
    if others:
        ways = "1 other way here also makes" if others == 1 else f"{others} other ways here also make"
        why.append(f"{ways} more than {MOST} tries.")
    return Hit(picture, path, why, marks[::-1], "high" if sure else "med")


def _through(db, way):
    """
    Name the functions on the way from one layer to the next.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    way : list of str
        The functions' ids.

    Returns
    -------
    str
        Such as ``, called through a, b and 2 more``. Empty for the first layer.
    """
    names = [db.execute("SELECT name FROM nodes WHERE id = ?", (node,)).fetchone()[0] for node in way]
    names = [name for name in names if "<" not in name]
    more = f" and {len(names) - NAMED} more" if len(names) > NAMED else ""
    return f", called through {', '.join(names[:NAMED])}{more}" if names else ""


RULE = Rule(
    "WH020",
    "Retries on top of retries",
    "high",
    (
        "The inner one may only try again after an error that the outer one gives up on.",
        "A setting that is read when the code runs may say another number.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
