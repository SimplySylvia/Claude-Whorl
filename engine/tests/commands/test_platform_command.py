"""``whorl platform``, run as a person runs it."""

import json
import sys

from whorl_core.__main__ import main

CODE = """
resource "aws_sqs_queue" "jobs" { name = "jobs" }
resource "aws_lambda_function" "mail" {
  function_name = "mail"
  image_uri     = "shop/mail:1"
}
resource "aws_lambda_event_source_mapping" "jobs" {
  event_source_arn = aws_sqs_queue.jobs.arn
  function_name    = aws_lambda_function.mail.arn
}
"""

COMPOSE = "services:\n  api: { image: shop/api, env_file: [.env, infra/.env.production] }"


def test_it_lists_what_the_app_runs_on(git, write, capsys):
    """Each part has its name, its line and what it leads to."""
    write({"infra/main.tf": CODE})
    assert main(["platform", str(git.root)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "infra (Terraform)",
        "  queue     jobs (SQS)  infra/main.tf:2",
        "            sends to mail",
        "  function  mail (Lambda)  infra/main.tf:3",
        "            what does this run?",
        "            runs shop/mail:1",
        "  2 parts, 1 wire",
    ]


def test_it_says_when_there_is_nothing(git, write, capsys):
    """A repo with no such files gets a line that says so."""
    write({"a.ts": "export const a = 1;"})
    assert main(["platform", str(git.root)]) == 0
    assert "no files that deploy the app" in capsys.readouterr().out


def test_files_with_passwords_are_never_opened(git, write):
    """Terraform's state, its variables files and ``.env`` files stay closed, and git isn't asked to read them either."""
    closed = [
        "infra/terraform.tfstate",
        "infra/terraform.tfstate.backup",
        "infra/prod.tfvars",
        "infra/a.auto.tfvars",
        ".env",
        "infra/.env.production",
    ]
    write(
        {
            "a.ts": "export const a = () => 1;",
            "infra/main.tf": CODE,
            "compose.yml": COMPOSE,
            **dict.fromkeys(closed, "password = 1"),
        }
    )
    seen, watching = [], [True]
    sys.addaudithook(lambda event, args: seen.append((event, args)) if watching and event in ("open", "subprocess.Popen") else None)
    try:
        assert main(["platform", str(git.root)]) == 0 and main(["export", str(git.root)]) == 0
    finally:
        watching.clear()
    said = [str(args[0]) if event == "open" else str(args[1]) for event, args in seen]
    assert any(path.endswith("infra/main.tf") for path in said)
    assert not [path for path in said for name in closed if path.endswith(name) or f"/{name}" in path or f"'{name}'" in path]


def test_a_service_that_whorl_can_not_read_is_named_too(git, write, capsys):
    """A folder with a Dockerfile and no TypeScript is what the part runs, and isn't asked for as an app of the map."""
    write({"src/mail/Dockerfile": "FROM golang:1.25", "src/mail/main.go": "package main", "infra/main.tf": CODE})
    assert main(["platform", str(git.root)]) == 0
    said = capsys.readouterr().out
    assert "is src/mail/ (not on the map): the image is called mail" in said
    assert "does this run" not in said
    assert main(["export", str(git.root)]) == 0


def test_a_person_fills_in_a_missing_match(git, write, capsys):
    """An app that nothing leads to is named. Once a person says what runs it, the first picture has it too."""
    package = '{"scripts": {"start": "node a.js"}}'
    write({"apps/api/package.json": package, "apps/api/a.ts": "export const a = () => 1;", "main.tf": CODE})
    assert main(["platform", str(git.root)]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "where does this run? apps/api/"
    assert main(["platform", str(git.root), "--runs", "mail", "apps/nope"]) == 1
    assert main(["platform", str(git.root), "--runs", "nope", "apps/api"]) == 1
    assert main(["platform", str(git.root), "--runs", "mail", "apps/api"]) == 0
    capsys.readouterr()
    assert main(["platform", str(git.root)]) == 0
    assert "is apps/api/: your team said so" in capsys.readouterr().out
    assert main(["export", str(git.root)]) == 0
    graph = json.loads((git.root / ".whorl" / "graph.json").read_text(encoding="utf-8"))
    assert [box["tech"]["runs_on"] for box in graph["nodes"] if box["label"] == "api"] == ["Lambda · mail (main.tf)"]
