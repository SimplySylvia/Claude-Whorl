"""What queues and clocks start."""

import pytest

BULL = "import Queue from 'bull'\nexport const mails = new Queue('mails', URL)\n"
MQ = "import { Worker } from 'bullmq'\n"
NEST = "import { Cron } from '@nestjs/schedule'\n"
TRIGGER = "import { task, schedules } from '@trigger.dev/sdk'\n"
HANDLE = "function a() {}\n"


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (BULL + "mails.process(async (job) => {})", ["queue mails runs <process>"]),
        (BULL + "mails.process(5, () => {})", ["queue mails runs <process>"]),
        (
            BULL + HANDLE + "mails.process('send', a)\nmails.process(JOB, 2, a)",
            ["queue mails JOB runs a", "queue mails send runs a"],
        ),
        (BULL + "postcss(plugins).process(css, opts)\nother.process(() => {})", []),
        (MQ + HANDLE + "new Worker<Job>('mails', a, {})", ["queue mails runs a"]),
        (MQ + HANDLE + "new Worker(Names.Mail as Name, wrap(a))", ["queue Names.Mail runs a"]),
        (
            MQ + "function make(db) { return () => {} }\nconst Q = 'mails'\nnew Worker(Q, make(db))",
            ["queue mails runs make"],
        ),
        (HANDLE + "new Worker('mails', a)", []),
        (
            NEST + "@Processor('m') class M { @Process({ name: 'x', concurrency: 2 }) one() {} two() {} }",
            ["queue m x runs M.one"],
        ),
        (
            NEST + "@Processor({ name: 'm' })\nexport class M extends WorkerHost { process() {} other() {} }",
            ["queue m runs M.process"],
        ),
    ],
)
def test_a_queue(listed, code, found):
    assert listed({"a.ts": code}) == found


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (NEST + "class T { @Cron('0 1 * * *', { name: 'x' }) night() {} }", ["timer 0 1 * * * x runs T.night"]),
        (NEST + "class T { @Cron(CronExpression.EVERY_HOUR) hour() {} }", ["timer CronExpression.EVERY_HOUR runs T.hour"]),
        (
            NEST + "class T { @Interval('x', 500) @Timeout(9) f() {} }",
            ["timer every 500 ms x runs T.f", "timer once after 9 ms runs T.f"],
        ),
        ("import cron from 'node-cron'\nexport const W = cron.schedule('0 0 * * *', () => {})", ["timer 0 0 * * * runs W"]),
        ("import { CronJob } from 'cron'\n" + HANDLE + "new CronJob(TIME, a, null, true)", ["timer TIME runs a"]),
        (
            "import { CronJob } from 'cron'\nconst TIME = process.env.TIME || '0 3 * * *'\n" + HANDLE + "new CronJob(TIME, a)",
            ["timer 0 3 * * * runs a"],
        ),
        (
            "import { CronJob } from 'cron'\n" + HANDLE + "CronJob.from({ cronTime: '* * * * *', onTick: a })",
            ["timer * * * * * runs a"],
        ),
        ("store.schedule('0 0 * * *', () => {})", []),
    ],
)
def test_a_clock(listed, code, found):
    assert listed({"a.ts": code}) == found


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (
            "inngest.createFunction({ id: 'f', triggers: [{ event: 'user/made' }, { cron: '0 0 * * *' }] }, a)",
            ["queue user/made f runs a", "timer 0 0 * * * f runs a"],
        ),
        ("inngest.createFunction({ id: 'f', triggers: [userMade] }, a)", ["queue userMade f runs a"]),
        ("inngest.createFunction({ id: 'f' }, { event: 'user/made' }, a)", ["queue user/made f runs a"]),
        ("inngest.createFunction({ id: 'f' }, a)", ["queue f f runs a"]),
        ("lambda.createFunction({ name: 'f' }, a)", []),
        (TRIGGER + "export const t = task({ id: 't', run: async () => {} })", ["queue t runs <run>"]),
        (TRIGGER + "export const t = schedules.task({ id: 't', cron: '0 0 * * *', run: a })", ["timer 0 0 * * * t runs a"]),
    ],
)
def test_a_service_that_runs_the_queue(listed, code, found):
    assert listed({"a.ts": HANDLE + code}) == found


def test_a_queue_from_another_file(listed):
    files = {"queues.ts": BULL, "a.ts": "import { mails } from './queues'\nmails.process('send', () => {})"}
    assert listed(files) == ["queue mails send runs <process>"]


def test_a_function_that_starts_the_worker_it_is_handed(listed):
    files = {
        "manager.ts": MQ + "export class Manager { static register(name: Name, run: Run) { new Worker(name, timed(run, name)) } }",
        "app.ts": "import { Manager } from './manager'\nimport { make, send } from './send'\nManager.register(Names.Mail, send, {})"
        "\nnames.forEach((name) => { Manager.register(name as Name, make(name)) })",
        "send.ts": "export const send = async () => {}\nexport function make(name) { return () => {} }",
        "app.test.ts": "import { Manager } from './manager'\nManager.register('test', () => {})",
    }
    assert listed(files) == ["queue Names.Mail runs send", "queue name runs make"]


def test_whose_name_is_a_constant_or_comes_from_elsewhere(listed):
    code = "export const NIGHT = '0 3 * * *'\nclass T { @Cron(NIGHT) a() {} @Cron(HOUR) b() {} }"
    assert listed({"a.ts": NEST + code}) == ["timer 0 3 * * * runs T.a", "timer HOUR runs T.b"]


def test_a_worker_whose_code_nobody_hands_over_is_still_listed(listed):
    assert listed({"a.ts": MQ + "export function start(run) { new Worker('mails', run) }"}) == ["queue mails runs "]
