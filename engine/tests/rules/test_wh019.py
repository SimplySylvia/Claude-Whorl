"""How WH019 follows work through functions, files and queues."""

import pytest

from whorl_core.rules.run import check
from whorl_core.store.update import update

NAMES = "export enum Jobs { All = 'all-teams', One = 'one-team' }\n"
START = "import { Queue, Worker } from 'bullmq'\nimport { Jobs } from './names'\nconst teams = new Queue('teams')\n"


@pytest.fixture
def found(git, write):
    """
    Find the queues that feed themselves in some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes the code of ``a.ts``. Gives the findings of WH019.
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
        write({"names.ts": NAMES, "a.ts": START + code})
        db = update(git.root, print).db
        findings = [one for one in check(db)["findings"] if one["rule"] == "WH019"]
        db.close()
        return findings

    return run


@pytest.mark.parametrize(
    ("body", "times"),
    [
        ("if (job.name === Jobs.One) { await teams.add(Jobs.One, {}) }", 1),
        ("if (job.name === Jobs.All) { await teams.add(Jobs.One, {}) }", 0),
        ("if (job.name === Jobs.All) return\nawait teams.add(Jobs.One, {})", 1),
        ("if (job.name !== Jobs.All) return\nawait teams.add(Jobs.One, {})", 0),
        ("switch (job.name) { case Jobs.All: case Jobs.One: await teams.add('one-team', {}); break }", 1),
        ("switch (job.name) { case Jobs.All: return\ncase Jobs.One: await teams.add(Jobs.All, {}) }", 0),
        ("await traced('x', async () => { await teams.add(Jobs.One, {}) })", 1),
        ("await Promise.all(list.map(async () => { await teams.add(Jobs.One, {}) }))", 0),
        ("teams.on('failed', async () => { await teams.add(Jobs.One, {}) })", 0),
        ("await pay().catch(async () => { await teams.add(Jobs.One, {}) })", 1),
        ("if (teams) await teams.add(Jobs.One, job.data)", 1),
        ("if (!teams) return\nawait teams.add(Jobs.One, job.data)", 1),
        ("if (job.data.more) await teams.add(Jobs.One, job.data)", 0),
        ("if (!job.data.team) throw new Error()\nawait teams.add(Jobs.One, job.data)", 0),
        ("await teams.add(Jobs.One, job.data, { removeOnComplete: true })", 1),
        ("await teams.add(Jobs.One, job.data, options)", 0),
        ("await teams.add(Jobs.One, job.data, { ...options })", 0),
        ("await teams.add(Jobs.One, { retries: 2 })", 0),
        ("await teams.add(Jobs.One, {}, { attempts: 3 })", 1),
        ("await teams.add(job.name, job.data)", 1),
        ("try { await pay() } finally { await teams.add(Jobs.One, {}) }", 1),
        ("await teams.add(job.data.next, {})", 0),
    ],
)
def test_what_ends_it(found, body, times):
    assert len(found(f"new Worker('teams', async (job) => {{\n{body}\n}})\n")) == times


def test_it_tells_the_whole_way(found):
    [finding] = found("""const mails = new Queue('mails')
new Worker('teams', async (job) => { await pay().catch(() => mails.add('tell', {})) })
new Worker('mails', async (job) => { await back() })
async function back() { await teams.add(Jobs.One, {}) }
""")
    assert finding["why"][:2] == [
        "Each time the work fails, mails.add (a.ts:5) hands on mails · tell, which starts the next step.",
        "Each time, teams.add (a.ts:7) hands on teams · one-team, which starts this work again.",
    ]
    assert [(mark["line"], mark.get("step")) for mark in finding["marks"]] == [(5, 1), (7, None)]
    assert (finding["at"], finding["confidence"]) == ("a.ts:5", "med")
