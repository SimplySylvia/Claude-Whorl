"""``post_triage``: explain a finding, and say whether it is likely wrong."""

import json

from ..store.words import say
from .claims import AGENT, box_of, check_quotes
from .tool import CantAnswer, Tool


def answer(chart, finding, explanation, cites, fp_reason=None, agent="claude"):
    """
    Keep an explanation, when all of it can be checked.

    Parameters
    ----------
    chart : tool.Map
        The map.
    finding : str
        The finding's id.
    explanation : str
        What goes on there.
    cites : list of str
        The boxes that show it.
    fp_reason : str, optional
        Why the finding is likely wrong.
    agent : str, optional
        Who says so.

    Returns
    -------
    str
        That it is kept.
    """
    one = next((one for one in chart.findings() if one["id"] == finding), None)
    if not one:
        raise CantAnswer(f"No finding is called {finding}. It is gone when its code was changed, or its rule was turned off.")
    own = {node for level in one["stack"] for node in level["nodes"]} | {step["node"] for step in one["path"]}
    pictures = dict(box_of(chart.db, node) for node in cites)
    cites, files = list(pictures), [picture["graph"]["file"] for picture in pictures.values()]
    if own.isdisjoint(cites):
        raise CantAnswer(f"Cite at least one box of this finding: {', '.join(sorted(own))}")
    check_quotes(chart, [explanation, fp_reason or ""], files)
    words = {"explanation": explanation, "fp_reason": fp_reason, "cites": json.dumps(cites)}
    say(chart.db, "triage", finding=finding, agent=agent, **words)
    likely = " as likely wrong" if fp_reason else ""
    return f"Kept: {finding} is explained{likely}. It stays open, since only a person can dismiss a finding."


TOOL = Tool(
    "post_triage",
    "Write down what a finding means, in one paragraph, for the person to read beside it. Describe the problem and never what to"
    " write instead. Every claim must be on a box that you cite, and code between backticks must be exactly what the file has."
    " Give fp_reason only when the code shows that the finding is likely wrong. A second one takes the place of the first.",
    {
        "finding": {"type": "string", "description": "The finding's id, such as wh-2f6c507845b3."},
        "explanation": {"type": "string", "minLength": 1, "description": "What happens there, and why it matters."},
        "cites": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": {"type": "string"},
            "description": "The boxes that show it, such as lp-46797afcd2236d85#head. findings gives those of the finding, and"
            " at least one must be. A function that callers or whorl_context names, such as fn-1b2c, can be cited too.",
        },
        "fp_reason": {"type": "string", "minLength": 1, "description": "Why it is likely a false positive."},
        "agent": AGENT,
    },
    ("finding", "explanation", "cites"),
    answer,
    writes=True,
)
