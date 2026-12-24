"""``whorl check``, run as a person would run it."""

from whorl_core.__main__ import main


def test_it_says_what_it_finds_and_why_it_might_be_wrong(git, write, capsys):
    write({"a.ts": "export function f() {\n  while (true) { step() }\n}"})
    assert main(["check", str(git.root)]) == 0
    out = capsys.readouterr().out
    assert "1 finding from 4 rules on 1 loop" in out
    assert "High  Loop with no reachable exit  a.ts:2  (WH001, wh-" in out
    assert "2. step() leads back to the start" in out
    assert "Might be wrong:" in out


def test_a_clean_repo_has_no_findings(git, write, capsys):
    write({"a.ts": "export function f() {}"})
    assert main(["check", str(git.root)]) == 0
    assert capsys.readouterr().out == "0 findings from 4 rules on 0 loops\n"


def test_a_repo_with_no_code_has_no_findings(git, capsys):
    assert main(["check", str(git.root)]) == 0
    assert capsys.readouterr().out == "0 findings from 4 rules on 0 loops\n"


def test_outside_a_repo_it_says_so(tmp_path, capsys):
    assert main(["check", str(tmp_path)]) == 1
    assert capsys.readouterr().err.startswith("whorl: ")
