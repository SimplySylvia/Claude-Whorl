"""Tell which findings are new, and which are gone."""

from collections import defaultdict

TOLD = ("high", "med")
"""The severities worth interrupting for."""

SAME = (
    lambda one: one["id"],
    lambda one: (one["rule"], one["place"]),
    lambda one: (one["rule"], tuple(one["path"])),
)
"""What makes two findings the same, surest first: nothing changed, only the code in it, or only the name or file around it."""


def short(finding):
    """
    Keep of a finding what it takes to know it again and to name it.

    Parameters
    ----------
    finding : dict
        The finding, as findings.json holds it.

    Returns
    -------
    dict
        ``id``, ``rule``, ``title``, ``at``, ``severity``, ``place``, ``path`` as texts, and ``told``: whether it is open and
        worth telling.
    """
    kept = {key: finding[key] for key in ("id", "rule", "title", "at", "severity")}
    kept["place"] = finding["stack"][-1]["graph"]
    kept["path"] = [step["text"] for step in finding["path"]]
    kept["told"] = finding["status"] == "open" and finding["severity"] in TOLD
    return kept


def compare(before, now, rules):
    """
    Compare two looks at a repo.

    Parameters
    ----------
    before, now : list of dict
        The findings of each, from `short`.
    rules : collections.abc.Container of str
        The rules that are on now. What a rule found that has since been turned off isn't gone.

    Returns
    -------
    new : list of dict
        Those of `now` worth telling that `before` didn't have, or had as less bad or dismissed.
    gone : list of dict
        Those of `before` worth telling that no rule finds any more.
    """
    known = [one for one in before if one["told"]]
    known, new = _without_pairs(known, [one for one in now if one["told"]])
    gone, _ = _without_pairs(known, [one for one in now if not one["told"]])
    return new, [one for one in gone if one["rule"] in rules]


def _without_pairs(before, now):
    """
    Leave out the findings that both lists have.

    Parameters
    ----------
    before, now : list of dict
        Findings.

    Returns
    -------
    before : list of dict
        What only the first list has. One finding never stands for two.
    now : list of dict
        What only the second list has.
    """
    for key in SAME:
        waiting = defaultdict(list)
        for one in before:
            waiting[key(one)].append(one)
        left = [one for one in now if not (waiting[key(one)] and waiting[key(one)].pop(0))]
        still = {id(one) for ones in waiting.values() for one in ones}
        before, now = [one for one in before if id(one) in still], left
    return before, now
