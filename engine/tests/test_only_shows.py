"""Whorl shows problems and doesn't fix them: nothing in the plugin can change code, and no finding says what to write."""

import json
import re
from pathlib import Path

import pytest

from parts import parts
from whorl_core.__main__ import main
from whorl_core.rules.registry import RULES
from whorl_core.serve.tools import TOOLS

ROOT = Path(__file__).resolve().parents[2]
"""The plugin's folder."""

READS = {"Read", "Grep", "Glob"}
"""Claude Code's own tools that only read."""

KEEPS = {"post_triage", "post_label"}
"""Whorl's tools that keep something: Claude's words, on the map."""

ADVICE = re.compile(
    r"\b(should|must|instead|consider|try (to|using)|fix\w*|recommend\w*|suggest\w*|better|you (can|could)|make sure|needs? to|"
    r"replace|refactor|wrap|rewrite|remove|add an?)\b",
    re.IGNORECASE,
)
"""Words that tell a person what to do. A finding only says what is there."""


def _fire():
    """
    Read the bad code of every rule.

    Returns
    -------
    dict of str to str
        What each file holds, by path. Each rule has its own folder.
    """
    rules = ROOT / "engine" / "rules" / "fixtures"
    files = {}
    for rule in RULES:
        made = parts("fire.ts", (rules / rule.id / "fire.ts").read_text(encoding="utf-8"))
        files |= {f"{rule.id.lower()}/{path}": text for path, text in made.items()}
    return files


def _code(folder):
    """
    Read all that belongs to the person.

    Parameters
    ----------
    folder : pathlib.Path
        The repo.

    Returns
    -------
    dict of str to bytes
        What each file holds, by path, without Whorl's own folder and git's.
    """
    files = (path for path in folder.rglob("*") if path.is_file())
    return {str(path): path.read_bytes() for path in files if not {".whorl", ".git"} & set(path.relative_to(folder).parts)}


@pytest.mark.parametrize("agent", sorted((ROOT / "agents").glob("*.md")), ids=lambda path: path.stem)
def test_an_agent_can_only_read_and_keep_its_words(agent):
    [named] = re.findall(r"^tools: (.+)$", agent.read_text(encoding="utf-8"), re.MULTILINE)
    tools = {tool.strip() for tool in named.split(",")}
    ours = {f"mcp__plugin_whorl_whorl__{tool.name}" for tool in TOOLS}
    assert tools <= READS | ours


def test_a_tool_reads_or_keeps_words():
    assert {tool.name for tool in TOOLS if tool.name.startswith("post_")} == KEEPS
    assert not [tool.name for tool in TOOLS if re.search(r"edit|write|apply|fix|patch|run", tool.name)]


def test_no_skill_asks_to_change_files():
    for skill in (ROOT / "skills").glob("*/SKILL.md"):
        [granted] = re.findall(r"^allowed-tools: (.+)$", skill.read_text(encoding="utf-8"), re.MULTILINE) or [""]
        assert not re.search(r"\b(Edit|Write|NotebookEdit)\b", granted), skill.parent.name


def test_no_command_changes_code(git, write, monkeypatch, capsys):
    write(_fire())
    monkeypatch.chdir(git.root)
    before = _code(git.root)
    commands = [["scan"], ["map"], ["entries"], ["check"], ["export"], ["rules", "--off", "WH015"], ["rules", "--on", "WH015"]]
    commands += [["open", "--no-browser"], ["history", "--commits", "2"], ["watch", "--once"]]
    for command in commands:
        assert main(command) in (0, 1), (command, capsys.readouterr().err)
        assert _code(git.root) == before, command
    found = json.loads((git.root / ".whorl" / "findings.json").read_text(encoding="utf-8"))["findings"]
    assert main(["dismiss", found[0]["id"], "--reason", "intended"]) == 0
    assert _code(git.root) == before


def test_no_finding_says_what_to_write(write, git):
    write({".whorl/config.toml": "[rules]\n" + "".join(f'{rule.id} = "on"\n' for rule in RULES), **_fire()})
    assert main(["export", str(git.root)]) == 0
    told = json.loads((git.root / ".whorl" / "findings.json").read_text(encoding="utf-8"))
    assert {finding["rule"] for finding in told["findings"]} == {rule.id for rule in RULES}
    said = [(rule, words) for rule, about in told["rules"].items() for words in (about["title"], *about["limits"])]
    for finding in told["findings"]:
        steps = [mark.get("note", "") for mark in finding["marks"]]
        said += [(finding["rule"], words) for words in (finding["title"], *finding["why"], *steps)]
    assert not [(rule, words) for rule, words in said if ADVICE.search(words)]
