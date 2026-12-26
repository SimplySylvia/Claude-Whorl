"""Speak MCP over stdin and stdout: one JSON message a line, a question in and its answer out."""

import json
import sqlite3

from ..mapfile.schema import errors
from ..rules.dismissed import BadDismissal
from ..rules.settings import BadSettings
from ..source.files import NotARepo
from .tool import CantAnswer

WITH_START = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
"""The versions of MCP that begin with ``initialize``, the newest first."""

WITHOUT_START = "2026-07-28"
"""The version that says its number with every question instead."""

VERSION_IN = "io.modelcontextprotocol/protocolVersion"
"""Where such a question has it, in ``params._meta``."""

SERVER_IN = "io.modelcontextprotocol/serverInfo"
"""Where its answers say who answers."""

ABOUT = (
    "Whorl has a map of this repo's TypeScript and Python code: which function calls which, the loops, and problems in the logic. Call"
    " whorl_context before you edit a function. Ids such as fn-1b2c and lp-3d4e name pictures on the map."
)
"""What Claude is told about the tools as a whole."""

BAD_JSON, BAD_REQUEST, NO_METHOD, BAD_PARAMS, NO_VERSION = -32700, -32600, -32601, -32602, -32022
"""The codes that MCP gives to what can be wrong with a message."""


class Refused(Exception):
    """
    A message that can't be answered.

    Parameters
    ----------
    code : int
        What is wrong, as a number.
    message : str
        The same in words.
    data : dict, optional
        What the other side needs to do better.
    """

    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.said = {"code": code, "message": message, **({"data": data} if data else {})}


class Server:
    """
    Answers messages.

    Parameters
    ----------
    tools : iterable of tool.Tool
        What can be asked.
    chart : tool.Map
        The map they read.
    version : str
        Whorl's own version.
    """

    def __init__(self, tools, chart, version):
        self.tools = {tool.name: tool for tool in tools}
        self.chart, self.me = chart, {"name": "whorl", "title": "Whorl", "version": version}

    def run(self, lines, out):
        """
        Answer every message until there are no more.

        Parameters
        ----------
        lines : iterable of bytes
            The messages.
        out : io.BufferedIOBase
            Where the answers go.
        """
        for line in lines:
            if line.strip() and (said := self.reply(line)) is not None:
                out.write(json.dumps(said, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "replace") + b"\n")
                out.flush()

    def reply(self, line):
        """
        Answer one message.

        Parameters
        ----------
        line : bytes
            The message.

        Returns
        -------
        dict or None
            The answer. None for a message that wants none.
        """
        try:
            message = json.loads(line)
        except ValueError:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": BAD_JSON, "message": "That isn't JSON."}}
        if not isinstance(message, dict) or not isinstance(message.get("method"), str):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": BAD_REQUEST, "message": "That isn't a request."}}
        if "id" not in message:
            return None
        head = {"jsonrpc": "2.0", "id": message["id"]}
        params = message.get("params")
        try:
            return {**head, "result": self._result(message["method"], params if isinstance(params, dict) else {})}
        except Refused as e:
            return {**head, "error": e.said}

    def _result(self, method, params):
        """
        Do what a request asks.

        Parameters
        ----------
        method : str
            What it asks.
        params : dict
            What goes with it.

        Returns
        -------
        dict
            The result.
        """
        meta = params.get("_meta")
        asked = meta.get(VERSION_IN) if isinstance(meta, dict) else None
        if asked is not None and asked != WITHOUT_START:
            wanted = {"supported": [WITHOUT_START, *WITH_START], "requested": asked}
            raise Refused(NO_VERSION, "Unsupported protocol version", wanted)
        does = {
            "initialize": self._start, "ping": self._nothing, "server/discover": self._discover,
            "tools/list": self._list, "tools/call": self._call,
        }
        if method not in does:
            raise Refused(NO_METHOD, f"There is no method {method}.")
        result = does[method](params)
        return {"resultType": "complete", **result, "_meta": {SERVER_IN: self.me}} if asked else result

    def _start(self, params):
        """
        Agree on a version.

        Parameters
        ----------
        params : dict
            ``protocolVersion`` is the one the other side wants.

        Returns
        -------
        dict
            The version, what this server offers and what it is for.
        """
        wanted = params.get("protocolVersion")
        version = wanted if wanted in WITH_START else WITH_START[0]
        return {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": self.me, "instructions": ABOUT}

    def _nothing(self, params):
        """
        Say that the server is there.

        Parameters
        ----------
        params : dict
            Nothing that matters.

        Returns
        -------
        dict
            Nothing.
        """
        return {}

    def _discover(self, params):
        """
        Say what this server is, for a version with no start.

        Parameters
        ----------
        params : dict
            Nothing that matters.

        Returns
        -------
        dict
            The versions it speaks and what it offers.
        """
        about = {"supportedVersions": [WITHOUT_START, *WITH_START], "capabilities": {"tools": {}}, "instructions": ABOUT}
        return {**about, "ttlMs": 3_600_000, "cacheScope": "public"}

    def _list(self, params):
        """
        List the tools.

        Parameters
        ----------
        params : dict
            Nothing that matters, as they all fit in one answer.

        Returns
        -------
        dict
            The tools.
        """
        meta = params.get("_meta")
        kept = {"ttlMs": 3_600_000, "cacheScope": "public"} if isinstance(meta, dict) and VERSION_IN in meta else {}
        tools = []
        for tool in self.tools.values():
            hints = {"readOnlyHint": not tool.writes, "openWorldHint": False}
            hints |= {"destructiveHint": False, "idempotentHint": True} if tool.writes else {}
            tools.append({"name": tool.name, "description": tool.about, "inputSchema": tool.schema(), "annotations": hints})
        return {"tools": tools, **kept}

    def _call(self, params):
        """
        Ask a tool.

        Parameters
        ----------
        params : dict
            Its ``name`` and ``arguments``.

        Returns
        -------
        dict
            The answer, or why there is none. That is an answer too, so that Claude can ask again in another way.
        """
        tool, given = self.tools.get(params.get("name")), params.get("arguments") or {}
        if not tool:
            raise Refused(BAD_PARAMS, f"There is no tool {params.get('name')}.")
        wrong = [f"{where or 'arguments'} {what}" for where, what in errors(given, tool.schema())]
        try:
            if wrong:
                raise CantAnswer("; ".join(wrong))
            with self.chart as chart:
                text, failed = tool.answer(chart, **given), False
        except (CantAnswer, NotARepo, BadSettings, BadDismissal, OSError, sqlite3.Error) as e:
            text, failed = str(e), True
        return {"content": [{"type": "text", "text": text}], "isError": failed}
