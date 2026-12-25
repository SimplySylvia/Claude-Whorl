"""Which worker picks up the work that a call hands out."""

import pytest

BULL = "import Queue from 'bull'\nexport const mails = new Queue('mails')\n"
WORK = "import { mails } from './q'\nmails.process('send', () => {})\nmails.process('drop', () => {})\n"
NEST = "import { Processor, Process, InjectQueue } from '@nestjs/bull'\n"
NAMES = "export const MAIL_QUEUE = 'mails'\nexport enum QueueJobs { Send = 'send' }\nexport const JOBS = { drop: 'drop' } as const\n"


@pytest.fixture
def given_to(git, write):
    """
    Tell where the work goes that some code hands out.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives a line for each piece of work: the queue, the job, and how many entries pick it up.
    """
    from whorl_core.entries.find import entries
    from whorl_core.entries.handed import handed_out
    from whorl_core.store.update import update

    def run(files):
        """
        Map the code and follow its work.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        list of str
            The lines.
        """
        write({"package.json": "{}", **files})
        db = update(git.root, print).db
        work = handed_out(db, entries(db))
        db.close()
        return [f"{one.to}/{one.job} {len(one.picked_up)}" for _, handed in sorted(work.items()) for one in handed]

    return run


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("import { mails } from './q'\nmails.add('send', {})", ["mails/send 1"]),
        ("import { mails } from './q'\nmails.add('other', {})", ["mails/other 0"]),
        ("import { mails } from './q'\nfunction f(kind) { mails.add(kind, {}) }", ["mails/ 2"]),
        ("import { mails } from './q'\nmails.addBulk([{ name: 'send', data: 1 }, { name: 'send', data: 2 }])", ["mails/send 1"]),
        ("import { mails } from './q'\nmails.addBulk(ids.map((id) => ({ name: 'send', data: id })))", ["mails/send 1"]),
        ("import { mails } from './q'\nmails.addBulk([{ name: 'send' }, { name: 'drop' }])", ["mails/ 2"]),
        ("import { mails } from './q'\nmails.addBulk(jobs)", ["mails/ 2"]),
        ("import { QueueJobs } from './names'\nimport { mails } from './q'\nmails.add(QueueJobs.Send, {})", ["mails/send 1"]),
        ("import { JOBS } from './names'\nimport { mails } from './q'\nmails.add(JOBS.drop, {})", ["mails/drop 1"]),
        ("const queue = new Set()\nqueue.add('send')", []),
        ("function f(queue) { queue.add('send') }", []),
    ],
)
def test_a_job_and_its_worker(given_to, code, found):
    assert given_to({"q.ts": BULL, "work.ts": WORK, "names.ts": NAMES, "a.ts": code}) == found


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (
            "class A { constructor(@InjectQueue(MAIL_QUEUE) private readonly mails: Queue) {} go() { this.mails.add('send', {}) } }",
            ["mails/send 1"],
        ),
        ("class A { @InjectQueue('mails') mails: Queue; go() { this.mails.add('send', {}) } }", ["mails/send 1"]),
        ("class A { seen = new Set(); go() { this.seen.add('send') } }", []),
    ],
)
def test_a_queue_that_nestjs_hands_in(given_to, code, found):
    worker = NEST + "import { MAIL_QUEUE } from './names'\n@Processor(MAIL_QUEUE) export class M { @Process('send') send() {} }"
    start = NEST + "import { MAIL_QUEUE } from './names'\n"
    assert given_to({"names.ts": NAMES, "m.ts": worker, "a.ts": start + code}) == found


def test_a_function_that_gives_the_queue(given_to):
    queue = (
        "import { Queue } from 'bullmq'\nexport class MailQueue {\n  static instance = null\n  static getInstance() {\n"
        "    MailQueue.instance = on ? new Queue('mails', {}) : null\n    return MailQueue.instance\n  }\n}\n"
    )
    ask = "import { MailQueue } from './q'\nexport function f() {\n  const queue = MailQueue.getInstance()\n  queue.add('send', {})\n}\n"
    chained = "import { MailQueue } from './q'\nMailQueue.getInstance()?.add('send', {})\n"
    worker = "import { Worker } from 'bullmq'\nnew Worker('mails', () => {})\n"
    assert given_to({"q.ts": queue, "a.ts": ask, "b.ts": chained, "w.ts": worker}) == ["mails/send 1", "mails/send 1"]


def test_a_queue_with_a_name_made_while_running_leads_nowhere(given_to):
    make = "import { Queue, Worker } from 'bullmq'\nexport function f(name) {\n  const q = new Queue(name)\n  q.add('send', {})\n}\n"
    assert given_to({"a.ts": make + "function w(name) { new Worker(name, () => {}) }\n"}) == []


def test_a_task_of_trigger_dev(given_to):
    tasks = "import { task } from '@trigger.dev/sdk'\nexport const zip = task({ id: 'zip-files', run: async () => {} })\n"
    asks = "import { zip } from './t'\nzip.trigger({})\ntasks.trigger('zip-files', {})\nbutton.trigger('click')\n"
    assert given_to({"t.ts": tasks, "a.ts": asks}) == ["zip-files/ 1", "zip-files/ 1"]


def test_events_of_inngest(given_to):
    names = "export const SENT_EVENT = 'mail/sent'\nexport const readEvent = eventType('mail/read', {})\n"
    work = (
        "import { SENT_EVENT, readEvent } from './names'\nconst a = inngest.createFunction({ id: 'a' }, { event: SENT_EVENT }, () => {})\n"
        "const b = inngest.createFunction({ id: 'b', triggers: [readEvent] }, () => {})\n"
        "const c = inngest.createFunction({ id: 'c' }, { event: 'mail/sent' }, () => {})\n"
    )
    asks = (
        "async function f(step) {\n  await inngest.send([{ name: 'mail/sent' }, { name: 'mail/read' }])\n"
        "  await step.sendEvent('x', { name: 'mail/lost' })\n}\n"
    )
    assert given_to({"names.ts": names, "w.ts": work, "a.ts": asks}) == ["mail/sent/ 2", "mail/read/ 1", "mail/lost/ 0"]
