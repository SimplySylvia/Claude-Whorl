"""Claude's questions get answers about the code as it is on disk, and nothing can be changed by asking."""

import json

import pytest

from whorl_core.__main__ import main
from whorl_core.serve.protocol import Server
from whorl_core.serve.tool import Map
from whorl_core.serve.tools import TOOLS

CODE = {
    "src/mail.ts": """export function send(order) {
  return post(order)
}
export class Box {
  close() { return 1 }
}
export class Door {
  close() { return 2 }
}
""",
    "src/orders.ts": """import { send } from "./mail"
export async function tell(orders) {
  for (const order of orders) {
    await prisma.order.findUnique({ where: { id: order.id } })
    await send(order)
  }
}
export function start(all) {
  all.map((orders) => tell(orders))
  all.tell()
}
""",
}


@pytest.fixture
def ask(git, write):
    """
    Map a repo and ask about it.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes a tool's name and its arguments. Gives whether it failed, and the text.
    """
    write(CODE)
    assert main(["map", str(git.root)]) == 0
    server = Server(TOOLS, Map(git.root, print), "1.0.0")

    def run(name, **given):
        """
        Ask one tool.

        Parameters
        ----------
        name : str
            The tool.
        **given : object
            Its arguments.

        Returns
        -------
        tuple of (bool, str)
            Whether it failed, and what it says.
        """
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": given}}
        result = server.reply(json.dumps(call).encode())["result"]
        return result["isError"], result["content"][0]["text"]

    return run


def test_context_says_what_surrounds_a_function(ask):
    failed, said = ask("whorl_context", file="src/orders.ts", symbol="tell")
    assert not failed
    assert "tell() src/orders.ts:2 fn-" in said
    assert "Called from (1): src/orders.ts:9" in said
    assert "send" in said
    assert "Loops (1): iteration line 3 lp-" in said
    assert "One query or request per item in a loop, src/orders.ts:4 (WH015, wh-" in said
    assert "A change can reach 2 functions in 1 file." in said
    assert "Not sure: 1 more call to something named tell couldn't be followed." in said


def test_context_of_a_file_leaves_out_calls_inside_it(ask):
    _, said = ask("whorl_context", file="src/orders.ts")
    assert "Called from: nowhere on the map" in said


def test_callers_say_the_line_and_how(ask):
    _, said = ask("callers", file="src/mail.ts", symbol="send")
    assert "send() src/mail.ts:1 fn-" in said.splitlines()[0]
    assert "- line 5 in tell() src/orders.ts:2 fn-" in said
    assert said.endswith("(awaited, in a loop)")


def test_impact_follows_calls_and_callbacks_back_to_the_start(ask):
    _, said = ask("impact", file="src/mail.ts", symbol="send")
    assert "3 functions in 1 file lead here" in said
    assert "- 1 call away: tell()" in said
    assert "- 3 calls away: start()" in said


def test_a_path_names_the_line_of_each_call(ask):
    end = {"to_file": "src/mail.ts", "to_symbol": "send"}
    _, said = ask("path", from_file="src/orders.ts", from_symbol="start", **end)
    assert [line.split(" src/")[0] for line in said.splitlines()] == ["1. start()", "2. map", "3. tell()", "4. send()"]
    assert "(handed to a call there)" in said.splitlines()[1]
    assert said.endswith("(called on line 5)")
    _, said = ask("path", from_file="src/mail.ts", from_symbol="send", to_file="src/orders.ts", to_symbol="start")
    assert "No chain of calls" in said and "The other way round there is one." in said


def test_a_finding_is_told_with_boxes_to_cite_and_no_fix(ask):
    _, said = ask("findings", rule="WH015")
    [name] = [word.strip("()") for word in said.split() if word.startswith("wh-")]
    _, whole = ask("findings", id=name)
    assert "[lp-" in whole and "It might be wrong:" in whole
    assert ask("findings", severity="info")[1] == "0 open findings"
    assert ask("findings", id="wh-0")[0]


def test_an_excerpt_is_the_code_as_it_is(ask):
    _, said = ask("excerpt", file="src/mail.ts", symbol="send")
    assert said == "src/mail.ts:1-3\n" + "\n".join(CODE["src/mail.ts"].splitlines()[:3])
    assert ask("excerpt", file="src/mail.ts", first=2)[1] == "src/mail.ts:2-2\n  return post(order)"
    assert ask("excerpt", file="src/mail.ts", first=900)[0]


def test_a_name_that_fits_several_or_none_gets_the_choices(ask):
    failed, said = ask("callers", file="src/mail.ts", symbol="close")
    assert failed and "Box.close (line 5), Door.close (line 8)" in said
    assert not ask("callers", file="src/mail.ts", symbol="Door.close")[0]
    failed, said = ask("callers", file="src/mail.ts", symbol="sent")
    assert failed and "It has send (line 1)" in said
    failed, said = ask("callers", file="lib/mail.ts", symbol="send")
    assert failed and "Did you mean src/mail.ts?" in said


def test_a_file_outside_the_repo_is_never_read(ask):
    for file in ("/etc/passwd", "../secret.ts", ".git/config"):
        assert ask("excerpt", file=file, first=1)[0]


def test_an_answer_after_an_edit_is_about_the_edited_code(ask, write):
    write({"src/new.ts": 'import { send } from "./mail"\nexport const again = () => send(1)\n'})
    assert "2 calls" in ask("callers", file="src/mail.ts", symbol="send")[1]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM nodes",
        "DROP TABLE nodes",
        "PRAGMA journal_mode = DELETE",
        "ATTACH DATABASE 'other.db' AS other",
        "SELECT 1; DELETE FROM nodes",
        "",
    ],
)
def test_a_question_in_sql_can_only_read(ask, sql):
    assert ask("query", sql=sql)[0]
    assert ask("query", sql="SELECT count(*) AS functions FROM nodes WHERE name = 'send'") == (False, "functions\n1")


def test_a_question_in_sql_that_never_ends_is_stopped(ask, monkeypatch):
    monkeypatch.setattr("whorl_core.serve.query.SECONDS", 0.05)
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n"
    failed, said = ask("query", sql=endless)
    assert failed and "took more than" in said
