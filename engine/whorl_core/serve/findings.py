"""``findings``: the problems on the map, and all about one."""

from ..commands.report import SAID, count
from ..rules.registry import RULES
from ..store.words import triage_of
from .functions import FILE, find_file
from .tool import CantAnswer, Tool

MOST = 30
"""How many findings are listed."""


def line_of(finding):
    """
    Say a finding in one line.

    Parameters
    ----------
    finding : dict
        The finding, as findings.json holds it.

    Returns
    -------
    str
        How bad it is, what it is, where, its rule and its id.
    """
    return f"{SAID[finding['severity']]}: {finding['title']}, {finding['at']} ({finding['rule']}, {finding['id']})"


def is_in(finding, file):
    """
    Tell whether a finding is about a file.

    Parameters
    ----------
    finding : dict
        The finding.
    file : str
        The file.

    Returns
    -------
    bool
        Whether its cause is there.
    """
    return finding["at"].rpartition(":")[0] == file


def answer(chart, file=None, rule=None, severity=None, status="open", explained=None, id=None):
    """
    List findings, or say all about one.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file, rule, severity : str, optional
        Only those there, of that rule, or that bad.
    status : str, optional
        ``open`` or ``dismissed``.
    explained : bool, optional
        Only those that Claude explained, or only the others.
    id : str, optional
        One finding.

    Returns
    -------
    str
        One line for each, the worst first.
    """
    found = chart.findings()
    said = triage_of(chart.db)
    if id:
        return _whole(found, id, said.get(id))
    file = find_file(chart, file) if file else None
    kept = [
        one
        for one in found
        if one["status"] == status
        and (not file or is_in(one, file))
        and (not rule or one["rule"] == rule)
        and (not severity or one["severity"] == severity)
        and (explained is None or (one["id"] in said) == explained)
    ]
    kept.sort(key=lambda one: list(SAID).index(one["severity"]))
    lines = [count(len(kept), f"{status} finding") + (f" in {file}" if file else "")]
    lines += [f"- {line_of(one)}" for one in kept[:MOST]]
    if len(kept) > MOST:
        lines.append(f"- and {len(kept) - MOST} more. Ask for one file, rule or severity.")
    return "\n".join(lines)


def _whole(found, name, said):
    """
    Say all about one finding.

    Parameters
    ----------
    found : list of dict
        Every finding.
    name : str
        Its id.
    said : dict or None
        What Claude said about it before.

    Returns
    -------
    str
        What was seen, step by step with the boxes to cite, why it fired, and when it might be wrong.
    """
    one = next((one for one in found if one["id"] == name), None)
    if not one:
        raise CantAnswer(f"No finding is called {name}. It is gone when its code was changed, or its rule was turned off.")
    lines = [line_of(one), "What happens:"]
    lines += [f"{number}. {step['text']} [{step['node']}]" for number, step in enumerate(one["path"], 1)]
    noted = [mark for mark in one["marks"] if mark.get("note")]
    lines += ["In the code:", *(f"- {mark['file']}:{mark['line']} {mark['kind']}: {mark['note']}" for mark in noted)]
    lines += ["Why it fired:", *(f"- {why}" for why in one["why"])]
    limits = next(rule.limits for rule in RULES if rule.id == one["rule"])
    lines += ["It might be wrong:", *(f"- {limit}" for limit in limits)] if limits else []
    if one["status"] == "dismissed":
        lines.append(f"Dismissed by {one['dismiss']['by']}: {one['dismiss']['reason']}. {one['dismiss']['note']}".rstrip(". ") + ".")
    if said:
        lines += [f"Explained by {said['agent']}: {said['explanation']} [{', '.join(said['cites'])}]"]
        lines += [f"Likely a false positive: {said['fp_reason']}"] if "fp_reason" in said else []
    return "\n".join(lines)


TOOL = Tool(
    "findings",
    "List the problems Whorl's rules see on the map, the worst first, or everything about one by its id. A finding describes a"
    " problem and never what to write instead.",
    {
        "file": {**FILE, "description": "Only those in this file, by its path from the top of the repo."},
        "rule": {"type": "string", "pattern": r"^WH\d{3}[a-z]?$", "description": "Only those of this rule, such as WH005."},
        "severity": {"enum": list(SAID), "description": "Only those this bad."},
        "status": {"enum": ["open", "dismissed"], "description": "open unless you say otherwise."},
        "explained": {"type": "boolean", "description": "true for only those that Claude explained, false for only the others."},
        "id": {"type": "string", "description": "One finding, such as wh-2f6c507845b3. The other arguments don't matter then."},
    },
    (),
    answer,
)
