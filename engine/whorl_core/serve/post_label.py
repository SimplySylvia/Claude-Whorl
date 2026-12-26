"""``post_label``: give parts of the map names that a person would use."""

from ..names.keys import key_of_code
from ..store.words import say
from .claims import AGENT, box_of, check_quotes
from .tool import CantAnswer, Tool

MOST = 40
"""How many names are taken at once."""

MOST_NAME = 40
"""How long a name may be, in characters."""

MOST_SUMMARY = 200
"""How long a sentence may be."""


def answer(chart, labels, agent="claude"):
    """
    Keep some names.

    Parameters
    ----------
    chart : tool.Map
        The map.
    labels : list of dict
        Each has ``node``, the id of a box or a picture, ``label``, the name, and maybe ``summary``, what it does.
    agent : str, optional
        Who says so.

    Returns
    -------
    str
        How many are kept, and why each of the others isn't.

    Raises
    ------
    CantAnswer
        When none of them can be kept.
    """
    refused = []
    for one in labels:
        try:
            node, key, file = _find(chart, one["node"])
            label, summary = _said(one)
            if file:
                check_quotes(chart, [label, summary or ""], [file])
            elif "`" in f"{label}{summary}":
                raise CantAnswer("Say what an app does without quoting code.")
        except CantAnswer as e:
            refused.append(f"{one['node']}: {e}")
        else:
            say(chart.db, "labels", node=node, agent=agent, label=label, summary=summary, code_key=key)
    if len(refused) == len(labels):
        raise CantAnswer("\n".join(refused))
    return "\n".join([f"Kept {len(labels) - len(refused)} of {len(labels)}.", *refused])


def _find(chart, node):
    """
    Find what a name is for.

    Parameters
    ----------
    chart : tool.Map
        The map.
    node : str
        The id of its box, or that of its picture.

    Returns
    -------
    box : str
        The box the name goes to.
    key : str
        What tells later whether it is still the same.
    file : str or None
        The file its code is in. None for an app.
    """
    kind = {"system": "app", "flow": "flow"}.get(node.partition("#")[0].partition("-")[0])
    if kind:
        for thing in chart.things(kind):
            if node in (thing.box, thing.box.removesuffix("#entry")):
                return thing.box, thing.key, thing.file
        raise CantAnswer(f"No {kind} on the map is called {node}. Use an id that unnamed gives.")
    box, picture = box_of(chart.db, node)
    graph = picture["graph"]
    return box, code_key(chart, graph.get("code_of", graph["id"]).removeprefix("fn-")), graph["file"]


def code_key(chart, function):
    """
    Make the key of a function as it is now.

    Parameters
    ----------
    chart : tool.Map
        The map.
    function : str
        The function's id.

    Returns
    -------
    str
        The key, from `names.keys`.
    """
    file, first, last = chart.db.execute("SELECT file, first_line, last_line FROM nodes WHERE id = ?", (function,)).fetchone()
    return key_of_code((chart.root / file).read_bytes().decode("utf-8", "replace").splitlines()[first - 1 : last])


def _said(one):
    """
    Read the words of a name.

    Parameters
    ----------
    one : dict
        One of the names, as Claude gave it.

    Returns
    -------
    label : str
        The name.
    summary : str or None
        What it does. A name or a sentence that is too long is refused.
    """
    label, summary = (" ".join(one.get(part, "").split()) for part in ("label", "summary"))
    for text, most in ((label, MOST_NAME), (summary, MOST_SUMMARY)):
        if len(text) > most:
            raise CantAnswer(f"“{text}” has {len(text)} characters, and {most} is the most.")
    if not label:
        raise CantAnswer("The name is empty.")
    return label, summary or None


TOOL = Tool(
    "post_label",
    "Give apps, flows, functions or loops on the map short names in everyday words, and say in a sentence what each does. The name"
    " from the code stays, and yours is marked as Claude's.",
    {
        "labels": {
            "type": "array",
            "minItems": 1,
            "maxItems": MOST,
            "items": {
                "type": "object",
                "properties": {
                    "node": {"type": "string", "description": "An id from unnamed, or a function or loop such as fn-1b2c or lp-3d4e."},
                    "label": {"type": "string", "description": f"At most {MOST_NAME} characters: Charge the card."},
                    "summary": {"type": "string", "description": f"One sentence of at most {MOST_SUMMARY} characters."},
                },
                "required": ["node", "label"],
                "additionalProperties": False,
            },
        },
        "agent": AGENT,
    },
    ("labels",),
    answer,
    writes=True,
)
