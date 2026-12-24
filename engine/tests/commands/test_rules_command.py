"""``whorl rules``, run as a person would run it."""

import pytest

from whorl_core.__main__ import main
from whorl_core.rules.registry import RULES


@pytest.fixture
def config(git, write):
    """
    Give the settings file, after a first line of code is in the repo.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    pathlib.Path
        Where the settings go.
    """
    write({"a.ts": ""})
    return git.root / ".whorl" / "config.toml"


def test_it_lists_every_rule_and_writes_nothing(git, config, capsys):
    assert main(["rules", str(git.root)]) == 0
    out = capsys.readouterr().out
    assert all(f"{rule.id}  " in out for rule in RULES)
    assert "WH001  High    Loop with no reachable exit\n" in out
    assert not config.exists()


def test_a_rule_goes_off_and_on_again(git, config, capsys):
    assert main(["rules", str(git.root), "--off", "wh001", "--off", "WH004"]) == 0
    assert "WH001  Off     Loop with no reachable exit\n" in capsys.readouterr().out
    assert main(["rules", str(git.root), "--on", "WH001"]) == 0
    out = capsys.readouterr().out
    assert "WH001  High " in out
    assert "WH004  Off " in out


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('[rules]\n# noisy\nWH004 = "low" # for now\n', '[rules]\n# noisy\nWH004 = "off" # for now\n'),
        ('skip = ["old/"]\n', 'skip = ["old/"]\n\n[rules]\nWH004 = "off"\n'),
        ("[rules]", '[rules]\nWH004 = "off"\n'),
        ('[rules]\nWH001 = "off"\n[rules.WH002]\nskip = ["a"]\n',
         '[rules]\nWH004 = "off"\nWH001 = "off"\n[rules.WH002]\nskip = ["a"]\n'),
    ],
)
def test_the_rest_of_the_file_stays_as_it_is(git, write, config, before, after):
    write({".whorl/config.toml": before})
    assert main(["rules", str(git.root), "--off", "WH004"]) == 0
    assert config.read_text() == after


@pytest.mark.parametrize(
    ("before", "word"),
    [
        ('[rules.WH004]\nseverity = "low"\n', "more than one setting"),
        ('rules = { WH001 = "low" }\n', "can't change"),
        ("[rules\n", "can't be read"),
    ],
)
def test_a_file_it_cannot_change_is_left_alone(git, write, config, capsys, before, word):
    write({".whorl/config.toml": before})
    assert main(["rules", str(git.root), "--off", "WH004"]) == 1
    assert word in capsys.readouterr().err
    assert config.read_text() == before


def test_a_rule_that_does_not_exist(git, config, capsys):
    assert main(["rules", str(git.root), "--off", "WH999"]) == 1
    assert "no such rule" in capsys.readouterr().err
    assert not config.exists()
