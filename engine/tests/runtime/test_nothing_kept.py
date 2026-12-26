"""Nothing that a person typed or sent is kept: not in the numbers, not in the log, not on the page."""

import json

import pytest
from tracing import span, write_traces
from whorl_core.__main__ import main
from whorl_core.mapfile.load import load
from whorl_core.page.write import write_view

CODE = {
    "package.json": '{"name": "shop", "scripts": {"start": "node ."}, "dependencies": {"express": "5", "pg": "8", "bullmq": "5"}}',
    "src/server.ts": """import express from "express";
import { Pool } from "pg";
import { Queue, Worker } from "bullmq";
const app = express();
const db = new Pool();
const mails = new Queue("mails");
app.get("/people/:id", async (req, res) => {
  const found = await db.query("SELECT * FROM people WHERE mail = $1", [req.query.mail]);
  for (const one of found.rows) await db.query("SELECT * FROM orders WHERE person = $1", [one.id]);
  await mails.add("hello", { to: req.query.mail });
  res.json(found.rows);
});
new Worker("mails", async job => { await fetch("https://mail.example/send"); });
app.listen(3000);
""",
}
"""A shop that looks up people by their mail."""

SENT = ("zoe.moss", "Quillfeather", "hunter2", "555-0199", "f81d4fae-7dec-11d0-a765-00a0c91e6bf6", "tok_51Hq")
"""Values from a request: a mail, a name, a password, a phone number, an id and a key. None of them is in the code."""

MAIL, NAME, PASSWORD, PHONE, ID, KEY = SENT

HTTP = {"kind": 2, "http__request__method": "GET"}
"""What a span of a request says."""

SQL = {"kind": 3, "db__system": "postgresql"}
"""What a span of a query says."""

QUEUE = {"bullmq__queue__name": "mails", "bullmq__job__name": "hello", "bullmq__job__id": ID, "bullmq__job__data": f"to {MAIL}"}
"""What a span of a job says."""

ASKED = (
    span(f"GET /people/{ID}", "a", ms=90, http__route="/people/:id", http__target=f"/people/{ID}?mail={MAIL}", **HTTP,
         url__query=f"mail={MAIL}&password={PASSWORD}", http__request__header__authorization=f"Bearer {KEY}",
         http__request__body=f'{{"name": "{NAME}"}}', enduser__id=MAIL, client__address=PHONE),
    span(f"GET /people/{ID}", "b", url__full=f"https://shop.example/people/{ID}?mail={MAIL}", **HTTP),
    span("GET", "c", url__path=f"/nowhere/{MAIL}/{KEY}", **HTTP),
    span("query", "d", "a", ms=40, db__statement=f"SELECT * FROM people WHERE mail = '{MAIL}' AND phone = \"{PHONE}\"", **SQL),
    span("query", "e", "a", db__query__text=f"SELECT * FROM orders /* for {NAME} */ WHERE person = '{ID}' -- {KEY}",
         db__query__parameter__0=ID, **SQL),
    span("query", "f", "a", db__statement=f"INSERT INTO people VALUES ('O\\'{NAME}', $tag${PASSWORD}$tag$)", **SQL),
    span("redis-SET", "g", "a", kind=3, db__system="redis", db__statement=f"SET session:{KEY} {MAIL}"),
    span("add", "h", "a", kind=4, bullmq__queue__operation="add", **QUEUE),
    span("job", "i", "h", kind=5, bullmq__queue__operation="process", failed=True, **QUEUE),
    span("GET", "j", "i", kind=3, http__request__method="GET", server__address="mail.example",
         url__full=f"https://zoe:{PASSWORD}@mail.example/send?to={MAIL}"),
    span(f'greet "{NAME}" {MAIL}@shop.example', "k", "a", code__function="greet", code__filepath="src/nowhere.ts"),
)
"""A request, its queries and its job, with the values in each place where OpenTelemetry puts some."""


@pytest.fixture
def kept(git, write, tmp_path, capsys):
    """
    Read a trace and its logs into the shop, and open the map.

    Parameters
    ----------
    git : object
        The repo.
    write : collections.abc.Callable
        Writes files in it.
    tmp_path : pathlib.Path
        Where the trace goes.
    capsys : pytest.CaptureFixture
        Hears what is printed.

    Returns
    -------
    dict of str to bytes
        What is in each file of ``.whorl``, and what was printed.
    """
    write(CODE)
    traces = write_traces(tmp_path / "traces.jsonl", *(_with_words(one) for one in ASKED), _log())
    assert main(["ingest", "otel", str(traces), "--repo", str(git.root)]) == 0
    whorl = git.root / ".whorl"
    write_view(whorl, *load(whorl)[:2])
    heard = capsys.readouterr()
    files = {path.relative_to(whorl).as_posix(): path.read_bytes() for path in whorl.rglob("*") if path.is_file()}
    return {**files, "printed": (heard.out + heard.err).encode()}


def _with_words(message):
    """
    Put values in the parts of a span beside its attributes.

    Parameters
    ----------
    message : dict
        A message from `tracing.span`.

    Returns
    -------
    dict
        The message, with an event, a link and a status that say something, and a computer that is named.
    """
    [about] = message["resourceSpans"]
    [made] = about["scopeSpans"][0]["spans"]
    says = [{"key": "exception.message", "value": {"stringValue": f"No person {NAME} with {MAIL}"}}]
    made["events"] = [{"name": "exception", "timeUnixNano": made["startTimeUnixNano"], "attributes": says}]
    made["links"] = [{"traceId": "t2", "spanId": "z", "attributes": says}]
    made["status"] = {**made["status"], "message": f"Wrong password {PASSWORD}"}
    made["traceState"] = f"user={MAIL}"
    about["resource"]["attributes"].append({"key": "process.command_line", "value": {"stringValue": f"node . --key={KEY}"}})
    return message


def _log():
    """
    Write a log line, as a collector puts it in the same file.

    Returns
    -------
    dict
        An OTLP message with only this line.
    """
    line = {"timeUnixNano": "1", "severityText": "ERROR", "body": {"stringValue": f"Sign-in failed for {MAIL} with {PASSWORD}"}}
    return {"resourceLogs": [{"resource": {}, "scopeLogs": [{"scope": {}, "logRecords": [line]}]}]}


def test_no_value_and_no_log_line_is_kept(kept):
    assert {"runtime/numbers.db", "runtime/measured.json", "graph.json", "findings.json", "view/data.js", "printed"} <= set(kept)
    leaks = {(name, value) for name, said in kept.items() for value in SENT if value.lower().encode() in said.lower()}
    assert not leaks


def test_what_it_did_is_kept(kept):
    page = kept["view/data.js"].decode()
    assert all(words in page for words in ("GET /people/:id", "SELECT people", "SELECT orders", "mails"))


def test_production_adds_no_finding(kept):
    page = json.loads(kept["view/data.js"].decode().removeprefix("window.WHORL=").rstrip(";\n"))
    assert page["findings"] == json.loads(kept["findings.json"])
    assert page["graph"]["runtime"]["evidence"], "the finding was seen in production, so there was something to add"
