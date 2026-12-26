"""Work out how serious a finding is."""

import re

LEVELS = ("info", "low", "med", "high")
"""From the least serious to the most."""

TESTS = re.compile(r"(^|/)(__tests__|__mocks__|tests?|e2e)/|[.-](test|spec)\.[cm]?tsx?$|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$")
"""Files that only run while a person tests the app."""


def reach_of(file):
    """
    Say who gets to run a file.

    Parameters
    ----------
    file : str
        The file.

    Returns
    -------
    str
        ``test`` for a test, else ``entry``.
    """
    return "test" if TESTS.search(file) else "entry"


def severity(base, reach, confidence):
    """
    Weigh how bad a problem is by who meets it and how sure the rule is.

    Parameters
    ----------
    base : str
        The rule's own level.
    reach : str
        From `reach_of`.
    confidence : str
        ``low``, ``med`` or ``high``.

    Returns
    -------
    str
        The base level, one lower in a test, and one lower when the confidence is low.
    """
    level = LEVELS.index(base) - (reach == "test") - (confidence == "low")
    return LEVELS[max(level, 0)]
