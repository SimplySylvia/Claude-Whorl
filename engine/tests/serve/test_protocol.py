"""The server speaks MCP as its two kinds of client expect, and never says anything else on stdout."""

import json
import subprocess
from pathlib import Path

import pytest

from whorl_core.serve.protocol import VERSION_IN, WITH_START, WITHOUT_START, Server
from whorl_core.serve.tool import Map
from whorl_core.serve.tools import TOOLS

WHORL = Path(__file__).resolve().parents[2] / "whorl"
WRITERS = ["post_triage", "post_label"]
NOW = {"_meta": {VERSION_IN: WITHOUT_START}}


@pytest.fixture
def say(git):
    """
    Start a server on a repo with no map.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.

    Returns
    -------
    collections.abc.Callable
        Takes a method and its params. Gives the whole answer.
    """
    server = Server(TOOLS, Map(git.root, print), "1.0.0")

    def run(method, params=None):
        """
        Send one request.

        Parameters
        ----------
        method : str
            What it asks.
        params : dict, optional
            What goes with it.

        Returns
        -------
        dict
            The answer.
        """
        return server.reply(json.dumps({"jsonrpc": "2.0", "id": 7, "method": method, "params": params or {}}).encode())

    return run


@pytest.mark.parametrize("wanted, given", [*((one, one) for one in WITH_START), ("1999-01-01", WITH_START[0])])
def test_a_client_that_starts_first_gets_its_version_or_the_newest(say, wanted, given):
    result = say("initialize", {"protocolVersion": wanted, "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})["result"]
    assert result["protocolVersion"] == given
    assert result["serverInfo"]["name"] == "whorl"
    assert "resultType" not in say("tools/list")["result"]


def test_a_client_that_never_starts_is_answered_too(say):
    result = say("server/discover", NOW)["result"]
    assert WITHOUT_START in result["supportedVersions"]
    listed = say("tools/list", NOW)["result"]
    assert listed["resultType"] == "complete" and listed["ttlMs"] > 0
    wrong = say("tools/list", {"_meta": {VERSION_IN: "2099-01-01"}})["error"]
    assert wrong["code"] == -32022 and WITHOUT_START in wrong["data"]["supported"]


def test_every_tool_says_what_it_takes_and_whether_it_writes(say):
    tools = say("tools/list")["result"]["tools"]
    assert [tool["name"] for tool in tools] == ["whorl_context", "callers", "impact", "path", "findings", "excerpt", "query", "draw", "unnamed", *WRITERS]
    for tool in tools:
        assert tool["annotations"]["readOnlyHint"] is (tool["name"] not in WRITERS)
        assert set(tool["inputSchema"]["required"]) <= set(tool["inputSchema"]["properties"])


def test_what_is_wrong_is_said_in_the_right_way(say):
    assert say("nothing/like/it")["error"]["code"] == -32601
    assert say("tools/call", {"name": "delete"})["error"]["code"] == -32602
    result = say("tools/call", {"name": "callers", "arguments": {"file": 3}})["result"]
    assert result["isError"] and "file should be a string" in result["content"][0]["text"]


def test_a_repo_without_a_map_is_left_alone(say, git):
    result = say("tools/call", {"name": "findings", "arguments": {}})["result"]
    assert result["isError"] and "/whorl:map" in result["content"][0]["text"]
    assert not (git.root / ".whorl").exists()


def test_stdout_has_one_answer_a_line_and_nothing_else(git, write):
    write({"src/a.ts": "export function a() {}\n"})
    subprocess.run([WHORL, "map", git.root], check=True, capture_output=True)
    asked = [
        {"jsonrpc": "2.0", "id": "one", "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "excerpt", "arguments": {"file": "src/a.ts", "first": 1}}},
    ]
    lines = "\n".join([*map(json.dumps, asked), "", "not json"])
    done = subprocess.run([WHORL, "serve", git.root], input=lines, capture_output=True, text=True, check=True)
    ping, code, bad = map(json.loads, done.stdout.splitlines())
    assert (ping["id"], ping["result"]) == ("one", {})
    assert code["result"]["content"][0]["text"] == "src/a.ts:1-1\nexport function a() {}"
    assert (bad["id"], bad["error"]["code"]) == (None, -32700)


def test_claude_code_can_start_it_from_a_linked_worktree(git, write, tmp_path):
    write({"src/a.ts": "export function a() {}\n"})
    subprocess.run(["git", "add", "."], cwd=git.root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a"], cwd=git.root, check=True)
    tree = tmp_path / "linked tree"
    subprocess.run(["git", "worktree", "add", "-qb", "linked", tree], cwd=git.root, check=True)
    subprocess.run([WHORL, "map", tree], check=True, capture_output=True)
    root = WHORL.parents[1]
    server = json.loads((root / ".mcp.json").read_text())["mcpServers"]["whorl"]
    words = [word.replace("${CLAUDE_PLUGIN_ROOT}", str(root)) for word in server["args"]]
    ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "whorl_context", "arguments": {"file": "src/a.ts"}}}
    done = subprocess.run([server["command"], *words], input=json.dumps(ask), cwd=tree / "src", capture_output=True, text=True, check=True)
    assert "src/a.ts: 1 function" in json.loads(done.stdout)["result"]["content"][0]["text"]
