"""How long a team lets each request and job take."""

import pytest
from whorl_core.entries.find import Entry
from whorl_core.rules.settings import BadSettings, read_settings
from whorl_core.runtime.budgets import budget_for, read_budgets


def _ms(root, kind, method, path):
    """
    Get the budget of one entry.

    Parameters
    ----------
    root : pathlib.Path
        The repo.
    kind : str
        The kind of entry.
    method : str
        Its method.
    path : str
        Its route or queue.

    Returns
    -------
    float or None
        The time in milliseconds.
    """
    return budget_for(read_budgets(root), Entry(kind, method, path, "a.ts", 1, "a", ()))


def test_the_closest_budget_counts(git, write):
    write({".whorl/config.toml": """[budgets]
requests = "1 s"
"/api/**" = "800 ms"
"/api/users/*" = "500 ms"
"/api/users/:id" = "300 ms"
"DELETE /api/users/:id" = "2.5 s"
jobs = "5 min"
"queue mails" = "10 s"
"""})
    root = git.root
    assert _ms(root, "route", "GET", "/") == 1000
    assert _ms(root, "route", "GET", "/api/a/b/c") == 800
    assert _ms(root, "route", "GET", "/api/users/me") == 500
    assert _ms(root, "route", "GET", "/api/users/[id]") == 300
    assert _ms(root, "route", "DELETE", "/api/users/:userId") == 2500
    assert _ms(root, "queue", "", "mails") == 10_000
    assert _ms(root, "timer", "", "0 * * * *") == 300_000
    assert read_settings(root)


def test_without_settings_there_is_none(git):
    assert _ms(git.root, "route", "GET", "/") is None


@pytest.mark.parametrize("line", ['requests = 300', 'requests = "300"', 'requests = "0 ms"', '"api/users" = "1 s"', 'request = "1 s"'])
def test_a_typing_mistake_is_named(git, write, line):
    write({".whorl/config.toml": f"[budgets]\n{line}\n"})
    with pytest.raises(BadSettings, match=r"config\.toml: .*budgets"):
        read_budgets(git.root)
