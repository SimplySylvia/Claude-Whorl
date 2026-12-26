"""The words on boxes, and the ids made from them."""

import re

LONGEST_LABEL = 48
"""How many characters of a label are kept. A box is cut on the screen too; this only stops very long ones."""

TIMERS = {"setTimeout", "setInterval"}
"""What the language offers to run something later."""

EVERYDAY = frozenset(
    "concat endsWith entries every filter findIndex flat flatMap forEach includes indexOf join keys lastIndexOf map reduce"
    " slice some sort splice split startsWith toFixed toISOString toLowerCase toString toUpperCase trim values".split()
)
"""Methods of lists, texts and dates. A call to one isn't resolved, as its owner's type isn't known, but says little."""

EVERYDAY_PYTHON = frozenset(
    "append copy count decode encode endswith extend format get index insert isdigit isoformat items join keys lower lstrip pop popitem"
    " replace reverse rstrip setdefault sort split splitlines startswith strip strftime title upper values".split()
)
"""The same for Python."""

WAITS = re.compile(r"^(sleep|delay|wait|pause)", re.I)
"""Names of functions that only let time pass."""


def cut(words):
    """
    Shorten a label.

    Parameters
    ----------
    words : str
        The label.

    Returns
    -------
    str
        At most `LONGEST_LABEL` characters.
    """
    return words if len(words) <= LONGEST_LABEL else words[: LONGEST_LABEL - 1] + "…"


def function_label(file, name):
    """
    Name a function as a person would.

    Parameters
    ----------
    file : str
        Its file.
    name : str
        Its full name.

    Returns
    -------
    str
        For example ``Cart.add()``. The code outside every function has the name of its file, and a function with no name of
        its own is called after what it is handed to, such as ``map``.
    """
    if name == "<file>":
        return file.rpartition("/")[2]
    last = re.sub(r"~\d+$", "", name.rpartition("/")[2])
    if last == "<return>":
        return "returned function"
    return cut(last[1:-1] if last.startswith("<") else f"{last}()")


def call_label(name, how):
    """
    Write a call.

    Parameters
    ----------
    name : str
        What it calls, as the facts have it.
    how : str
        ``call``, ``new`` or ``jsx``.

    Returns
    -------
    str
        For example ``stripe.charges.create``, ``new Queue()`` or ``<Row>``.
    """
    name = name.replace("?", "…")
    return cut({"new": f"new {name}()", "jsx": f"<{name}>"}.get(how, name))


def loop_label(kind, text):
    """
    Write what a loop goes round on.

    Parameters
    ----------
    kind : str
        How it is written: ``for``, ``for-of``, ``for-in``, ``while`` or ``do``.
    text : str
        Its condition, or ``order of orders``.

    Returns
    -------
    str
        For example ``for order of orders`` or ``while (true)``.
    """
    if kind.startswith("for-"):
        return cut(f"for {text}")
    return cut({"do": f"do … while ({text})", "for": f"for ({text or ';;'})"}.get(kind, f"while ({text})"))


def lines_label(first, last=None):
    """
    Write where some code is.

    Parameters
    ----------
    first, last : int
        Its first and last line.

    Returns
    -------
    str
        For example ``L4`` or ``L4–7``.
    """
    return f"L{first}" if last in (None, first) else f"L{first}–{last}"


class Ids:
    """
    Gives the boxes of one picture their ids.

    Parameters
    ----------
    picture : str
        The picture's id.

    Notes
    -----
    An id is made of what the box says and not of its place, so that a box is still the same one when others come and go.
    """

    def __init__(self, picture):
        self.picture, self.used = picture, {}

    def new(self, words):
        """
        Make the id of a box.

        Parameters
        ----------
        words : str
            What the box says.

        Returns
        -------
        str
            The id. A second box with the same words gets ``~2``.
        """
        words = re.sub(r"\s+", "_", words).replace("#", "~")
        number = self.used[words] = self.used.get(words, 0) + 1
        return f"{self.picture}#{words}" + (f"~{number}" if number > 1 else "")


def call_tags(name, leads, waits):
    """
    Mark what a call does besides running code.

    Parameters
    ----------
    name : str
        What it calls, as the facts have it.
    leads : str
        Where it leads: ``function``, ``value``, ``package``, ``builtin`` or ``unresolved``.
    waits : bool
        Whether it is awaited.

    Returns
    -------
    list of str
        ``timer``, ``wait`` or ``io``, or nothing. ``io`` is the network, or a package that is waited for.
    """
    last = name.rpartition(".")[2]
    if last in TIMERS:
        return ["timer"]
    if waits and WAITS.search(last):
        return ["wait"]
    if name == "fetch" or (waits and leads == "package"):
        return ["io"]
    return []
