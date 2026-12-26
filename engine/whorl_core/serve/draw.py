"""``draw``: what a branch changes, as a picture for its pull request."""

from ..draw.ask import CantDraw, Wanted, answer
from ..draw.proof import PROOF
from ..packages import PackagesMissing
from ..rules.settings import BadSettings
from ..source.files import NotARepo
from .tool import CantAnswer, Tool


def draw(map, compare, target="", form="", proof=None, **titles):
    """
    Draw what changed, or list it.

    Parameters
    ----------
    map : tool.Map
        The map.
    compare : str
        The branch that this one goes into.
    target : str, optional
        What to draw.
    form : str, optional
        ``png`` or ``mermaid``.
    proof : dict, optional
        What else is known, as `draw.proof.PROOF` has it.
    **titles : str
        Claude's words above the picture: ``title``, ``before`` and ``after``.

    Returns
    -------
    str
        As `draw.ask.answer` gives it.
    """
    try:
        return answer(map.root, compare, Wanted(target, form, "", titles, proof), map.tell)
    except (CantDraw, NotARepo, BadSettings, PackagesMissing, OSError) as e:
        raise CantAnswer(str(e)) from e


TOOL = Tool(
    name="draw",
    about=(
        "What this branch changes, as a picture for its pull request. Without a target it lists the changes: those worth a picture,"
        " with the reason, and those that words can tell. It says first which databases, buckets or queues the change would"
        " delete. With a target it draws that one, and gives the file and its alt text. It compares commits, so commit first."
    ),
    takes={
        "compare": {"type": "string", "description": "The branch that this one goes into, such as origin/main"},
        "target": {"type": "string", "description": "An id from the list, such as lp-73d65c05db086cd4"},
        "form": {"type": "string", "enum": ["png", "mermaid"], "description": "Default: words alone, with no picture"},
        "title": {"type": "string", "description": "What the picture shows, in at most ten plain words"},
        "before": {"type": "string", "description": "What the half for before shows, in a few plain words"},
        "after": {"type": "string", "description": "What the half for after shows, in a few plain words"},
        "proof": PROOF,
    },
    needs=("compare",),
    answer=draw,
)
