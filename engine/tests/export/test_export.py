"""``whorl export`` writes the whole map, and the same code always gives the same files."""

import json

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load

CODE = {
    "package.json": '{"name": "shop"}',
    "src/orders.ts": """import { send } from "./mail"
export async function tell(orders) {
  for (const order of orders) {
    await prisma.order.findUnique({ where: { id: order.id } })
    send(order)
  }
  orders.forEach((order) => {
    while (true) { order.next() }
  })
}
""",
    "src/mail.ts": "export function send(order) {\n  log(order)\n}\n",
}


@pytest.fixture
def export(git, write):
    """
    Export some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives what is in both files, as text.
    """

    def run(files):
        """
        Write the files and export them.

        Parameters
        ----------
        files : dict of str to (str or None)
            What each holds, by path.

        Returns
        -------
        tuple of (str, str)
            What graph.json and findings.json hold.
        """
        write(files)
        assert main(["export", str(git.root)]) == 0
        return tuple((git.root / ".whorl" / name).read_text() for name in ("graph.json", "findings.json"))

    return run


def test_the_files_hold_the_whole_map_and_pass_the_checks(git, export, capsys):
    export(CODE)
    graph, findings, checked = load(git.root / ".whorl")
    assert [problems for _, problems in checked] == [[], []]
    assert graph["app"] == {"name": "shop"}
    titles = [picture["title"] for picture in graph["graphs"]]
    assert titles[:3] == ["shop", "mail.ts", "orders.ts"]
    assert titles[3:] == ["send()", "tell()", "for order of orders · orders.ts:3", "while (true) · orders.ts:8"]
    assert graph["sources"]["src/mail.ts"] == {"start_line": 1, "lines": CODE["src/mail.ts"].split("\n")}
    assert {finding["rule"] for finding in findings["findings"]} == {"WH001", "WH015"}
    assert capsys.readouterr().out.startswith(f"7 pictures, {len(graph['nodes'])} boxes, 2 findings\n")


def test_a_function_that_did_not_fit_in_the_one_around_it_has_its_own_picture(git, export):
    tests = "".join(f"  it('{n}', () => {{\n" + "".join(f"    step{n}{i}()\n" for i in range(9)) + "  })\n" for n in range(9))
    graph = json.loads(export({"a.ts": f"describe('all', () => {{\n{tests}}})\n"})[0])
    assert len(graph["graphs"]) > 3
    assert load(git.root / ".whorl")[2] == [("graph.json", []), ("findings.json", [])]


def test_an_update_gives_the_same_files_as_starting_from_nothing(git, export):
    first = export(CODE)
    changed = export({"src/mail.ts": "export function send() {}\n", "src/new.ts": "export const go = () => { while (true) {} }"})
    assert changed != first
    assert export({"src/mail.ts": CODE["src/mail.ts"], "src/new.ts": None}) == first
    (git.root / ".whorl" / "graph.db").unlink()
    assert export({}) == first


def test_windows_line_ends_change_nothing(export):
    plain = json.loads(export(CODE)[0])
    windows = json.loads(export({"src/mail.ts": CODE["src/mail.ts"].replace("\n", "\r\n")})[0])
    assert windows["sources"] == plain["sources"]


def test_without_a_name_in_package_json_the_app_has_the_name_of_the_folder(git, export):
    assert json.loads(export({"a.ts": "export function f() { g() }", "package.json": "[]"})[0])["app"]["name"] == git.root.name


def test_the_files_are_whole_and_nothing_is_left_beside_them(git, export):
    export(CODE)
    export(CODE)
    assert sorted(file.name for file in (git.root / ".whorl").iterdir()) == [".gitignore", "findings.json", "graph.db", "graph.json"]


def test_the_five_worst_open_findings_are_named_and_the_rest_counted(export, capsys):
    forever = "export function f{0}() {{ while (true) {{ go() }} }}\n"
    export({**{f"f{n}.ts": forever.format(n) for n in range(7)}, "src/orders.ts": CODE["src/orders.ts"]})
    named = capsys.readouterr().out.split("\n\n")[1].splitlines()
    assert len(named) == 6
    assert all(line.startswith("High  ") and "WH001, wh-" in line for line in named[:5])
    assert named[5] == "… and 4 more findings"


def test_with_no_findings_none_are_named(export, capsys):
    export({"a.ts": CODE["src/mail.ts"]})
    assert capsys.readouterr().out.endswith("findings.json\n")


def test_a_repo_with_no_code_gets_no_files(git, capsys):
    assert main(["export", str(git.root)]) == 1
    assert "no TypeScript or Python code" in capsys.readouterr().err
    assert not (git.root / ".whorl" / "graph.json").exists()
