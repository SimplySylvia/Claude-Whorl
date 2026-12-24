"""Read the notes a person leaves in the code for Whorl, such as ``// whorl-ignore WH004: reason="kept for a demo"``."""

import re

from .syntax import text

NOTE = re.compile(r"whorl-ignore\b(?P<rules>[^:]*)(?::(?P<rest>.*))?", re.DOTALL)
"""A note, wherever it starts in the comment."""

REASON = re.compile(r"""^\s*(?:reason\s*=\s*)?(?P<quote>["']?)(?P<said>.*?)(?P=quote)\s*(?:\*/)?\s*$""", re.DOTALL)
"""What comes after the colon. The word ``reason`` and the quotes may be left out."""


def read_note(comment):
    """
    Read a comment that may be a note.

    Parameters
    ----------
    comment : tree_sitter.Node
        The comment.

    Returns
    -------
    dict or None
        ``rules``, the ids it names, and ``reason``, empty when it gives none. None for any other comment.
    """
    found = NOTE.search(text(comment))
    if found is None:
        return None
    reason = REASON.match(found["rest"] or "")
    return {"rules": re.findall(r"[^\s,*/]+", found["rules"]), "reason": " ".join(reason["said"].split()) if reason else ""}
