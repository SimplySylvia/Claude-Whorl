"""The shapes of an implicit state machine that the criteria document names, and which of them the States view finds."""

import pytest

from whorl_core.export.make import make_map

FLAGS = """
export function Position() {
  const [isLoading, setIsLoading] = useState(true)
  const [isError, setIsError] = useState(false)
  const [position, setPosition] = useState(null)
  const found = (where) => { setPosition(where); setIsLoading(false); setIsError(false) }
  const failed = () => { setIsError(true); setIsLoading(false) }
  useWatch(found, failed)
  if (isLoading) return <p>Loading</p>
  return isError ? <p>Failed</p> : <Map at={position} />
}
"""

SCATTERED = {
    "src/order.ts": 'export interface Order { id: string; status: "PENDING" | "PAID" | "SHIPPED" | "REFUNDED" }',
    "src/pay.ts": "import type { Order } from './order'\n"
    "export function pay(order: Order) { if (order.status === 'PENDING') order.status = 'PAID' }",
    "src/admin.ts": "import type { Order } from './order'\nexport function adminFix(order: Order) { order.status = 'SHIPPED' }",
}

STEPS = """
export async function wizard(io: Io) {
  let step = 1
  let done = false
  while (!done) {
    if (step === 1) { await io.ask(); step = 2 }
    else if (step === 2) { step = 3 }
    else done = true
  }
}
"""

DISTRIBUTED = {
    "prisma/schema.prisma": 'datasource db {\n  provider = "postgresql"\n}\nenum JobStatus {\n  QUEUED\n  RUNNING\n  DONE\n}\n'
    "model Job {\n  id String @id\n  status JobStatus @default(QUEUED)\n}\n",
    "src/start.ts": "export const start = (id: string) => prisma.job.update({ where: { id }, data: { status: 'RUNNING' } })",
    "src/finish.ts": "export const finish = (id: string) => pool.query(`UPDATE \"Job\" SET status = 'DONE' WHERE id = $1`, [id])",
}

BY_DATA = """
export function Users() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const load = async () => { try { setData(await get()) } catch (e) { setError(e) } }
  if (data) return <List rows={data} />
  return error ? <p>{error.message}</p> : <button onClick={load} />
}
"""


@pytest.fixture
def listed(git, write):
    """
    Map some code and read the States view.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds. Gives the states of each machine by its name, those that are only possible with a ``?``.
    """

    def run(files):
        """
        Map a repo.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        dict of str to list of str
            The states, by name.
        """
        write(files)
        boxes = [box for box in make_map(git.root, print)[0]["nodes"] if box["id"].startswith("sm-index")]
        return {box["label"] + "?" * ("tags" in box): box["candidate"]["states"] for box in boxes}

    return run


@pytest.mark.parametrize(
    ("files", "found"),
    [
        ({"src/a.tsx": FLAGS}, {"Position flags": ["isLoading", "isError"]}),
        (SCATTERED, {"Order.status": ["PENDING", "PAID", "SHIPPED", "REFUNDED"]}),
        ({"src/a.ts": STEPS}, {"wizard step": ["1", "2", "3"]}),
        (DISTRIBUTED, {"Job.status": ["QUEUED", "RUNNING", "DONE"]}),
        # Which of them has a value is the state here, and no name says it.
        ({"src/a.tsx": BY_DATA}, {}),
    ],
)
def test_each_shape_of_the_criteria_is_found(listed, files, found):
    assert listed(files) == found


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("step = 2 }", "step += 1 }"),  # a count
        ("step = 3 }", "step = next() }"),  # anything
        ("let step = 1", "let step = first()"),
        ("else if (step === 2)", "else if (io.ready)"),  # compared once
        ("while (!done) {", "while (!done) { let step = 1\n"),  # starts anew each turn
        ("let done = false", "let done = false\n  io.on(() => { step = 9 * 9 })"),
    ],
)
def test_a_loop_without_fixed_steps_is_no_machine(listed, before, after):
    assert before in STEPS
    assert listed({"src/a.ts": STEPS.replace(before, after)}) == {}


def test_the_steps_of_a_loop_have_their_moves(git, write):
    write({"src/a.ts": STEPS})
    graph, _ = make_map(git.root, print)
    labels = {box["id"]: box["label"] for box in graph["nodes"] if box["id"].startswith("st-")}
    assert [(labels[wire["from"]], labels[wire["to"]]) for wire in graph["edges"] if wire["from"] in labels] == [("1", "2"), ("2", "3")]
