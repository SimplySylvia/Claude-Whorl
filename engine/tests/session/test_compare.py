"""Which findings count as new, and which as gone."""

from whorl_core.session.compare import compare

ON = {"WH001", "WH002"}


def one(name, **other):
    """
    Make a finding.

    Parameters
    ----------
    name : str
        Its id.
    **other : object
        What to change.

    Returns
    -------
    dict
        As `compare.short` gives it.
    """
    made = {"id": name, "rule": "WH001", "title": "Loop", "at": "a.ts:1", "severity": "high", "place": f"lp-{name}"}
    return {**made, "path": [f"while {name}"], "told": True, **other}


def test_the_same_findings_give_nothing():
    """Two looks at the same code."""
    assert compare([one("a"), one("b")], [one("b"), one("a")], ON) == ([], [])


def test_a_known_finding_whose_code_changed_is_not_new():
    """The id changes with the code, but the loop is still the same one."""
    assert compare([one("a")], [one("b", place="lp-a")], ON) == ([], [])


def test_a_known_finding_that_moved_to_another_function_is_not_new():
    """Only its place is another one."""
    assert compare([one("a")], [one("b", path=["while a"])], ON) == ([], [])


def test_a_second_finding_in_the_same_place_is_new():
    """One known finding can't stand for two."""
    second = one("b", place="lp-a")
    assert compare([one("a")], [one("a"), second], ON) == ([second], [])


def test_one_that_got_worse_or_is_no_longer_dismissed_is_new():
    """It wasn't worth telling before."""
    assert compare([one("a", told=False)], [one("a")], ON) == ([one("a")], [])


def test_a_dismissed_one_is_not_gone():
    """The rule still finds it."""
    assert compare([one("a")], [one("a", told=False)], ON) == ([], [])


def test_gone_means_no_rule_finds_it():
    """A rule that was turned off doesn't make its findings go away."""
    assert compare([one("a")], [], ON) == ([], [one("a")])
    assert compare([one("a", rule="WH009")], [], ON) == ([], [])
