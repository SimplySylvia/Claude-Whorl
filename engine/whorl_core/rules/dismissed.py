"""Keep what people say about findings that are wrong or meant, in ``.whorl/dismissed.json`` in the repo."""

import json

from ..own_folder import make_own_folder

PLACE = ".whorl/dismissed.json"
"""Where they are kept, from the top of the repo. The team commits it."""

REASONS = {
    "false-positive": "False positive",
    "intended": "Intended",
    "test-only": "Test-only code",
    "wont-fix": "Won't fix",
    "other": "Other",
}
"""Why a finding can be dismissed, and how that is written."""

FIELDS = ("rule", "loop", "at", "reason", "note", "by")
"""What is kept of each. ``loop`` is the picture it is on, which is a function's when it isn't about a loop."""


class BadDismissal(Exception):
    """A finding can't be dismissed, or the file can't be read. The message says why, for the person to read."""


def read_dismissed(root):
    """
    Read what a repo's team dismissed.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to dict
        By the finding's id: the `FIELDS`.

    Raises
    ------
    BadDismissal
        When the file can't be read, for one after a merge that left its marks in it.
    """
    place = root / PLACE
    if not place.exists():
        return {}
    try:
        said = json.loads(place.read_text(encoding="utf-8"))
    except ValueError as e:
        raise BadDismissal(f"{PLACE} can't be read: {e}") from e
    good = isinstance(said, dict) and all(
        isinstance(one, dict) and all(isinstance(one.get(name), str) for name in FIELDS) and one["reason"] in REASONS
        for one in said.values()
    )
    if not good:
        raise BadDismissal(f"{PLACE} can't be read: each finding needs {', '.join(FIELDS)}, with a reason Whorl knows")
    return said


def dismiss(root, finding, reason, note, by):
    """
    Dismiss a finding.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    finding : dict
        The finding, as findings.json holds it.
    reason : str
        A key of `REASONS`.
    note : str
        More about it, in the person's words. It can be empty, but not for ``other``.
    by : str
        Who says so.

    Raises
    ------
    BadDismissal
        When ``other`` comes without a note, or the file can't be read.
    """
    if reason == "other" and not note.strip():
        raise BadDismissal("Say why in a note, with --note")
    file = finding["at"].rpartition(":")[0]  # no line, since it would be wrong after the next change
    said = {"rule": finding["rule"], "loop": finding["stack"][-1]["graph"], "at": file}
    said.update(reason=reason, note=note.strip(), by=by)
    _write(root, {**read_dismissed(root), finding["id"]: said})


def restore(root, finding):
    """
    Take a dismissal back.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    finding : str
        The finding's id.

    Raises
    ------
    BadDismissal
        When it isn't dismissed there, or the file can't be read.
    """
    said = read_dismissed(root)
    if finding not in said:
        raise BadDismissal(f"{finding} isn't in {PLACE}")
    del said[finding]
    _write(root, said)


def _write(root, said):
    """
    Write the file, by id, so that the same dismissals always give the same file.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    said : dict of str to dict
        As `read_dismissed` gives them.
    """
    make_own_folder((root / PLACE).parent)
    words = json.dumps(dict(sorted(said.items())), indent=2, ensure_ascii=False)
    (root / PLACE).write_text(words + "\n", encoding="utf-8")
