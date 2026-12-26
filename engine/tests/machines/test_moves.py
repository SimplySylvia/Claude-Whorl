"""Each state machine has a picture: its states, and which code moves it from one to the next."""

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load

TYPE = 'export interface Order { id: string; status: "new" | "paid" | "sent" | "lost"; note: string }\n'

SCHEMA = """
enum Status {
  NEW
  PAID
  SENT
}
model Order {
  id     String @id
  status Status @default(NEW)
  @@map("orders")
}
"""


@pytest.fixture
def machines(git, write):
    """
    Map some code and read its state machines.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by its path. Gives each machine by what carries it. Its ``transitions`` are a dict of what
        each wire says, by the two states. One that no check comes before ends in ``!``.
    """

    def run(files):
        """
        Map the code.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by its path.

        Returns
        -------
        dict of str to dict
            The machines.
        """
        write(files)
        assert main(["export", str(git.root)]) == 0
        graph, _, checked = load(git.root / ".whorl")
        assert [problems for _, problems in checked] == [[], []]
        boxes = {box["id"] for box in graph["nodes"]}
        for machine in graph["machines"]:
            assert all(f"{machine['id']}#{state['name']}" in boxes for state in machine["states"])
            machine["transitions"] = {
                (move["from"], move["to"]): move["writer"] + ("" if move["guarded"] else " !") for move in machine["transitions"]
            }
        return {machine["carrier"]: machine for machine in graph["machines"]}

    return run


@pytest.mark.parametrize(
    ("code", "starts"),
    [
        ('if (order.status === "new") order.status = "paid"', {"new"}),
        ('if ("new" === order.status && order.note) { order.status = "paid" }', {"new"}),
        ('if (order.status !== "new") return\n  order.status = "paid"', {"new"}),
        ('if (!(order.status === "new")) { throw new Error() }\n  order.status = "paid"', {"new"}),
        ('if (order.status === "new" || order.status === "lost") order.status = "paid"', {"new", "lost"}),
        ('if (["new", "lost"].includes(order.status)) order.status = "paid"', {"new", "lost"}),
        ('switch (order.status) { case "new": case "lost": order.status = "paid"; break; case "sent": break }', {"new", "lost"}),
        ('order.status = "new"\n  await send()\n  order.status = "paid"', {"new"}),
        ('order.status = "new"\n  try { await send() } catch { order.status = "paid" }', {"new"}),
        ('if (order.status !== "new") return\n  await lock(async () => { order.status = "paid" })', {"new"}),
        # Nothing is known of these.
        ('order.status = "paid"', {"*"}),
        ('if (order.note === "new") order.status = "paid"', {"*"}),
        ('if (order.status === "new" || order.note) order.status = "paid"', {"*"}),
        ('if (other.status === "new") order.status = "paid"', {"*"}),
        ('if (order.status !== "new") log()\n  order.status = "paid"', {"*"}),
        ('if (order.status !== "new") return\n  if (order.note) order.status = word\n  order.status = "paid"', {"*"}),
    ],
)
def test_where_a_move_starts_is_what_the_code_knows(machines, code, starts):
    ship = 'export function ship(order: Order) {\n  if (order.status === "paid") order.status = "sent"\n}\n'
    text = f"{TYPE}export async function pay(order: Order, other: Order, word: any) {{\n  {code}\n}}\n{ship}"
    found = machines({"src/pay.ts": text})["Order.status"]["transitions"]
    assert {start for start, end in found if end == "paid"} == starts
    assert found["paid", "sent"] == "ship()"
    assert found.get(("*", "paid"), "pay() !") == "pay() !"


def test_what_a_move_never_starts_from_is_said(machines):
    code = f"""{TYPE}
export function lose(order: Order) {{ if (order.status === "sent") return; order.status = "lost" }}
export function ship(order: Order) {{ if (order.status === "new") order.status = "sent" }}
"""
    order = machines({"src/a.ts": code})["Order.status"]
    assert order["transitions"] == {("*", "lost"): "lose() · unless sent", ("new", "sent"): "ship()"}
    marks = {state["name"]: set(state) - {"name"} for state in order["states"]}
    assert marks == {"new": {"dead"}, "paid": {"dead"}, "sent": {"terminal"}, "lost": {"terminal"}}


def test_a_status_in_the_database_is_one_machine_for_prisma_and_sql(machines):
    code = """
import { Status } from "@prisma/client"
export async function pay(id: string) {
  await prisma.order.update({ where: { id, status: Status.NEW }, data: { status: Status.PAID } })
}
export async function send(id: string) {
  const order = await prisma.order.findUnique({ where: { id } })
  if (order.status !== "PAID") throw new Error("not paid")
  await prisma.$transaction(async (tx) => {
    await tx.order.update({ where: { id }, data: { status: "SENT" } })
  })
}
export async function reopen(id: string) {
  await db.query("UPDATE orders SET status = 'NEW' WHERE id = $1", [id])
}
export async function retry(id: string) {
  await db.query("UPDATE orders SET status = 'PAID', tries = 0 WHERE id = $1 AND status IN ('SENT', 'NEW')", [id])
}
"""
    seed = 'export const fill = () => prisma.order.updateMany({ where: {}, data: { status: "SENT" } })\n'
    found = machines({"src/a.ts": code, "prisma/schema.prisma": SCHEMA, "prisma/seed.ts": seed, "src/a.test.ts": seed})
    order = found["Order.status"]
    assert order["initial"] == "NEW" and "kept in the database +2" in order["score_why"]
    assert order["transitions"] == {
        ("NEW", "PAID"): "pay(), retry()", ("PAID", "SENT"): "send()", ("*", "NEW"): "reopen() !", ("SENT", "PAID"): "retry()",
    }  # fmt: skip


def test_a_react_state_starts_with_what_it_is_made_with(machines):
    code = """
export function Panel() {
  const [step, setStep] = useState<"form" | "busy" | "done" | "failed">("form")
  const save = async () => {
    setStep("busy")
    try { await post(); setStep("done") } catch { setStep("failed") }
  }
  return step === "busy" ? <Spinner /> : <Form onSave={save} onReset={() => setStep("form")} />
}
"""
    panel = machines({"src/panel.tsx": code})["Panel step"]
    assert panel["initial"] == "form"
    assert panel["transitions"] == {
        ("*", "busy"): "save()", ("busy", "done"): "save()", ("busy", "failed"): "save()", ("*", "form"): "onReset",
    }  # fmt: skip


def test_flags_show_the_combinations_that_the_code_makes(machines):
    code = """
export function Page() {
  const [isOpen, setOpen] = useState(false)
  const [isBusy, setBusy] = useState(false)
  const start = () => { setOpen(true); setBusy(true) }
  const stop = () => { setOpen(false); setBusy(false) }
  if (isOpen && isBusy) return <Wait />
  return isOpen || isBusy ? <Go onStart={start} onStop={stop} /> : null
}
"""
    flags = machines({"src/page.tsx": code})["Page flags"]
    assert flags["flags"]["names"] == ["isOpen", "isBusy"]
    assert [row[:2] for row in flags["flags"]["rows"]] == [["on", "on"], ["off", "off"]]


def test_an_enum_names_the_states_too(machines):
    code = """
enum Status { New = "new", Paid = "paid", Sent = "sent" }
class Order { status: Status = Status.New }
export function pay(order: Order) { if (order.status === Status.New) order.status = Status.Paid }
export function send(order: Order) { if (order.status === Status.Paid) order.status = Status.Sent }
"""
    order = machines({"src/a.ts": code})["Order.status"]
    assert list(order["transitions"]) == [("New", "Paid"), ("Paid", "Sent")]
    assert [state["name"] for state in order["states"]] == ["New", "Paid", "Sent"]


@pytest.mark.parametrize(
    ("write_more", "is_dead"),
    [
        ('prisma.order.update({ where: { id }, data: { note: "x" } })', True),
        ("prisma.order.update({ where: { id }, data: { ...input } })", False),
        ("prisma.order.create({ data: input })", False),
        ("prisma.shop.update({ where: { id }, data: { orders: { create: input } } })", False),
    ],
)
def test_no_state_is_called_unused_when_a_write_may_set_it_unseen(machines, write_more, is_dead):
    schema = SCHEMA.replace("model Order {", "model Shop {\n  id String @id\n  orders Order[]\n}\nmodel Order {")
    pay = 'prisma.order.update({ where: { id, status: "NEW" }, data: { status: "PAID" } })'
    code = f"export const pay = (id) => {pay}\nexport const other = (id, input) => {write_more}\n"
    states = machines({"prisma/schema.prisma": schema, "src/a.ts": code})["Order.status"]["states"]
    assert [state["name"] for state in states if state.get("dead")] == (["SENT"] if is_dead else [])


def test_no_state_is_called_unused_when_the_setter_goes_to_other_code(machines):
    code = """export function Panel() {
  const [tab, setTab] = useState<"info" | "files" | "log">("info")
  if (tab === "info") return <Tabs onChange={setTab} />
  if (tab === "log") return <Log onClose={() => setTab("files")} />
  return <Files onBack={() => setTab("info")} />
}
"""
    [panel] = machines({"src/panel.tsx": code}).values()
    assert not any(state.get("dead") for state in panel["states"])
