"""How WH020 counts the tries of loops, helpers, packages and queues, and multiplies them."""

import pytest

from whorl_core.rules.run import check
from whorl_core.store.update import update

FILES = {
    "retry.ts": """
export async function withRetry(run, { retries = 3 } = {}) {
  for (let attempt = 0; attempt <= retries; attempt++) {
    try { return await run() } catch (error) { if (attempt === retries) throw error; await sleep(100) }
  }
}
""",
    "jobs.ts": "export const JOB = { attempts: 6, removeOnComplete: true }\n",
}
START = """
import { Queue, Worker } from 'bullmq'
import { backOff } from 'exponential-backoff'
import pRetry from 'p-retry'
import { withRetry } from './retry'
import { JOB } from './jobs'
"""
LOOP = """
async function load() {{
  {start}
    try {{ {body} }} catch (error) {{ {caught} }}
  }}
  {end}
}}
"""


@pytest.fixture
def found(git, write):
    """
    Find the stacked retries in some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes the code of ``a.ts``. Gives the findings of WH020.
    """

    def run(code):
        """
        Check the code.

        Parameters
        ----------
        code : str
            What comes after `START`.

        Returns
        -------
        list of dict
            The findings.
        """
        write({**FILES, "a.ts": START + code})
        db = update(git.root, print).db
        findings = [one for one in check(db)["findings"] if one["rule"] == "WH020"]
        db.close()
        return findings

    return run


def total(findings):
    """
    Get the sum that the only finding tells.

    Parameters
    ----------
    findings : list of dict
        The findings.

    Returns
    -------
    str or None
        Such as ``5 × 4 = 20``. None without a finding.
    """
    if not findings:
        return None
    (one,) = findings
    said = next(line for line in one["why"] if " = " in line)
    return said.partition("that makes ")[2].partition(" tries")[0]


@pytest.mark.parametrize(
    ("start", "tries"),
    [
        ("for (let attempt = 0; attempt < 4; attempt++) {", 4),
        ("for (let attempt = 1; attempt <= 4; attempt++) {", 4),
        ("for (let attempt = 0; attempt <= 4; attempt++) {", 5),
        ("const MAX = 4\n  for (let i = 0; i < MAX; i++) {", 4),
        ("const MAX = settings.max ?? 4\n  for (let i = 0; MAX > i; i++) {", 4),
        ("let tries = 0\n  while (tries++ < 4) {", 4),
    ],
)
def test_it_counts_the_turns_of_a_loop(found, start, tries):
    body = "return await backOff(() => fetch('/x'), { numOfAttempts: 5 })"
    code = LOOP.format(start=start, body=body, caught="last = error", end="throw last")
    assert total(found(code)) == f"{tries} × 5 = {tries * 5}"


@pytest.mark.parametrize(
    ("inner", "outer", "said"),
    [
        ("backOff(() => fetch('/x'))", "pRetry(() => load(), { retries: 2 })", "3 × 10 = 30"),
        ("backOff(() => fetch('/x'), { numOfAttempts: 4 })", "withRetry(() => load())", "4 × 4 = 16"),
        ("withRetry(() => fetch('/x'), { retries: 1 })", "withRetry(() => load(), { retries: 5 })", "6 × 2 = 12"),
        ("backOff(() => fetch('/x'), { numOfAttempts: env.TRIES })", "withRetry(() => load(), { retries: 6 })", "7 × 2 = at least 14"),
        ("backOff(() => fetch('/x'), { numOfAttempts: 1 })", "pRetry(() => load())", None),
        ("backOff(() => fetch('/x'), { numOfAttempts: 3 })", "withRetry(() => load(), { retries: 2 })", None),
        ("withRetry(() => fetch('/x')).catch(() => null)", "pRetry(() => load())", None),
    ],
)
def test_it_multiplies_what_helpers_and_packages_say(found, inner, outer, said):
    findings = found(f"const load = async () => {{ return await {inner} }}\nexport const start = async () => await {outer}\n")
    assert total(findings) == said
    assert [one["confidence"] for one in findings] == ([] if said is None else ["med" if "least" in said else "high"])


@pytest.mark.parametrize(
    ("queue", "add", "said"),
    [
        ("{ defaultJobOptions: { attempts: 5 } }", "work.add('x', {})", "5 × 4 = 20"),
        ("{}", "work.add('x', {}, { attempts: 3 })", "3 × 4 = 12"),
        ("{ defaultJobOptions: JOB }", "work.add('x', {})", "6 × 4 = 24"),
        ("{}", "work.add('x', {}, JOB)", "6 × 4 = 24"),
        ("{}", "work.add('x', {}, { ...JOB, delay: 5 })", "6 × 4 = 24"),
        ("{}", "work.addBulk(list.map((one) => ({ name: 'x', data: one, opts: { attempts: 7 } })))", "7 × 4 = 28"),
        ("{}", "work.add('x', {})", None),
    ],
)
def test_it_reads_how_often_a_queue_tries(found, queue, add, said):
    code = f"const work = new Queue('work', {queue})\nexport const later = () => {add}\n"
    assert total(found(f"{code}new Worker('work', async () => {{ await withRetry(() => fetch('/x')) }})\n")) == said


def test_a_loop_can_hold_a_helper_of_its_own_function(found):
    code = LOOP.format(
        start="for (let i = 0; i < 3; i++) {",
        body="return await withRetry(() => fetch('/x'))",
        caught="if (i === 2) throw error",
        end="",
    )
    (one,) = found(code)
    assert total([one]) == "3 × 4 = 12"
    assert [mark["step"] for mark in one["marks"]] == [2, 1]


def test_ways_to_the_same_place_are_one_finding(found):
    calls = "\n".join(f"export const start{number} = () => pRetry(() => load(), {{ retries: {number} }})" for number in (3, 5, 9))
    (one,) = found(f"const load = async () => await withRetry(() => fetch('/x'))\n{calls}\n")
    assert total([one]) == "10 × 4 = 40"
    assert one["why"][-1] == "2 other ways here also make more than 10 tries."


def test_two_that_wait_for_different_errors_do_not_add_up(found):
    inner = "async function inner() {\n  for (let i = 0; i < 5; i++) {\n    try { return await save() } "
    inner += "catch (error) { if (!%s(error)) throw error }\n  }\n  throw new Error()\n}\n"
    outer = LOOP.format(
        start="for (let i = 0; i < 5; i++) {",
        body="return await inner()",
        caught="if (!isTaken(error)) throw error",
        end="throw new Error()",
    )
    assert total(found(inner % "isLocked" + outer)) is None
    assert total(found(inner % "isTaken" + outer)) == "5 × 5 = 25"
