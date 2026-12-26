"""What Terraform's own functions give, for those that shape names, lists and settings."""

import json
import re

from .values import Text, Unknown, is_known, join, read_json, refs, spell


def call(name, given):
    """
    Work out a function.

    Parameters
    ----------
    name : str
        Its name.
    given : list
        What it is handed.

    Returns
    -------
    object
        What it gives. `Unknown` with all it was handed when that can't be told.
    """
    try:
        if name in FUNCTIONS:
            return FUNCTIONS[name](*given)
        if name in PLAIN and all(map(is_known, given)):
            return PLAIN[name](*given)
    except (TypeError, ValueError, KeyError, IndexError, AttributeError, re.error):
        pass
    return Unknown(frozenset(refs(given)))


def _merge(*maps):
    """
    Put maps together. One that isn't known hides nothing of the others.

    Parameters
    ----------
    *maps : object
        The maps. A later one wins.

    Returns
    -------
    object
        One map, or `Unknown` when none is known.
    """
    known = [one for one in maps if isinstance(one, dict)]
    if not known and any(one is not None for one in maps):
        return Unknown(frozenset(refs(list(maps))))
    return {key: value for one in known for key, value in one.items()}


def _concat(*lists):
    """
    Put lists after each other.

    Parameters
    ----------
    *lists : object
        The lists.

    Returns
    -------
    list
        All their items. A list that isn't known is one item.
    """
    return [item for one in lists for item in (one if isinstance(one, list) else [one])]


def _first(*values):
    """
    Choose what ``try`` and ``coalesce`` would.

    Parameters
    ----------
    *values : object
        The values, best first.

    Returns
    -------
    object
        The first when it says something. When it isn't known, the others are options.
    """
    said = [value for value in values if value is not None and value != ""]
    if not said or not isinstance(said[0], Unknown):
        return said[0] if said else None
    return Unknown(frozenset(refs(said)), tuple(value for value in said if not isinstance(value, Unknown)))


def _lookup(where, key, default=None):
    """
    Take a value from a map.

    Parameters
    ----------
    where : object
        The map.
    key : object
        Its key.
    default : object, optional
        What to give when the map doesn't have it.

    Returns
    -------
    object
        The value.
    """
    if isinstance(where, dict) and isinstance(key, str):
        return where.get(key, default)
    return Unknown(frozenset(refs([where, key, default])))


def _items(value):
    """
    Turn a value into a list, for ``toset`` and ``tolist``.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    object
        The same, since a list and a set are both kept as a list.
    """
    return value


def _join(between, items):
    """
    Put texts together.

    Parameters
    ----------
    between : str
        What stands between them.
    items : list
        The texts.

    Returns
    -------
    object
        One text.
    """
    if not isinstance(items, list):
        return Unknown(frozenset(refs(items)))
    parts = [part for item in items for part in (between, item)][1:]
    return join(parts) if parts else ""


def _format(form, *given):
    """
    Fill in a form such as ``%s-api``.

    Parameters
    ----------
    form : str
        The form.
    *given : object
        What goes in it.

    Returns
    -------
    object
        The text.
    """
    pieces, values = re.split(r"%[-+ #0]*\d*(?:\.\d+)?[sdvqf]", form), [*given]
    parts = [part for at, piece in enumerate(pieces) for part in ([piece, values[at]] if at < len(pieces) - 1 else [piece])]
    return join(parts)


def _flatten(items):
    """
    Take lists in a list apart.

    Parameters
    ----------
    items : object
        The list.

    Returns
    -------
    list
        One list without lists in it.
    """
    return [inner for item in items for inner in (_flatten(item) if isinstance(item, list) else [item])]


def _replace(text, old, new):
    """
    Replace a part of a text.

    Parameters
    ----------
    text : object
        The text. Its unknown parts stay.
    old : str
        What to look for: a pattern when it stands between slashes.
    new : str
        What to put there.

    Returns
    -------
    object
        The new text.
    """
    if isinstance(text, Text):
        return join([_replace(part, old, new) if isinstance(part, str) else part for part in text.parts])
    if len(old) > 1 and old[0] == old[-1] == "/":
        return re.sub(old[1:-1], new, text)
    return text.replace(old, new)


def _spelled(value):
    """
    Turn a number into text.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    object
        The text. What isn't known stays as it is.
    """
    return spell(value) if isinstance(value, (bool, int, float)) else value


def _number(value):
    """
    Turn a text into a number.

    Parameters
    ----------
    value : str or int or float
        The text.

    Returns
    -------
    int or float
        A whole number where it is one.
    """
    return int(float(value)) if float(value) == int(float(value)) else float(value)


def _cased(change):
    """
    Make a function that changes letters.

    Parameters
    ----------
    change : collections.abc.Callable
        Changes a str.

    Returns
    -------
    collections.abc.Callable
        Does so for a text with unknown parts too.
    """

    def run(text):
        """
        Change the letters.

        Parameters
        ----------
        text : object
            The text.

        Returns
        -------
        object
            The changed text.
        """
        if isinstance(text, Text):
            return join([change(part) if isinstance(part, str) else part for part in text.parts])
        return change(text) if isinstance(text, str) else Unknown(frozenset(refs(text)))

    return run


FUNCTIONS = {
    "merge": _merge, "concat": _concat, "try": _first, "coalesce": _first, "lookup": _lookup, "toset": _items, "tolist": _items,
    "tomap": _items, "sensitive": _items, "nonsensitive": _items, "jsonencode": _items, "yamlencode": _items,
    "jsondecode": read_json,
    "join": _join, "format": _format, "flatten": _flatten, "replace": _replace, "lower": _cased(str.lower),
    "upper": _cased(str.upper),
    "title": _cased(str.title), "trimspace": _cased(str), "tostring": _spelled,
    "element": lambda items, at: items[at % len(items)], "one": lambda items: items[0] if items else None,
    "compact": lambda items: [item for item in items if item is not None and item != ""],
    "keys": lambda where: [*sorted(where)] if isinstance(where, dict) else Unknown(frozenset(refs(where))),
    "values": lambda where: [where[key] for key in sorted(where)] if isinstance(where, dict) else Unknown(frozenset(refs(where))),
    "length": lambda value: len(value) if isinstance(value, (str, list, dict)) else Unknown(frozenset(refs(value))),
    "setproduct": lambda *lists: [
        [one, *rest] for one in lists[0] for rest in ([[two] for two in lists[1]] if len(lists) == 2 else [])
    ],
}  # fmt: skip
"""Functions that can be worked out when only some of what they are handed is known."""

PLAIN = {
    "tonumber": _number, "tobool": lambda value: str(value).lower() == "true",
    "min": min, "max": max, "abs": abs, "ceil": lambda value: -int(-value // 1), "floor": lambda value: int(value // 1),
    "split": lambda between, text: text.split(between), "contains": lambda items, one: one in items,
    "distinct": lambda items: [*dict.fromkeys(items)],
    "substr": lambda text, start, size: text[start:][: size if size >= 0 else None], "trimprefix": str.removeprefix,
    "trimsuffix": str.removesuffix,
    "trim": str.strip, "startswith": str.startswith, "endswith": str.endswith, "reverse": lambda items: items[::-1], "sort": sorted,
    "zipmap": lambda names, values: dict(zip(names, values, strict=False)), "range": lambda *given: [*range(*given)], "sum": sum,
    "regexall": lambda pattern, text: re.findall(pattern, text), "basename": lambda path: path.rpartition("/")[2],
    "can": lambda _: True, "slice": lambda items, start, end: items[start:end], "index": lambda items, one: items.index(one),
    "parseint": lambda text, base: int(text, base), "base64encode": lambda text: json.dumps(text),
}  # fmt: skip
"""Functions that need to know all they are handed."""
