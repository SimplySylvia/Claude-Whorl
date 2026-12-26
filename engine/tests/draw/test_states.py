"""What a change does to a status: which state follows which, before and after."""

from whorl_core.draw.ask import Wanted, answer

SCHEMA = """enum OrderStatus {
  NEW
  PAID
  CANCELLED
}
model Order {
  id     String @id
  status OrderStatus @default(NEW)
}
"""

PAY = """export async function pay(id) {
  await prisma.order.updateMany({ where: { id, status: 'NEW' }, data: { status: 'PAID' } })
}
"""

CANCEL = """export async function cancel(id) {
  await prisma.order.updateMany({ where: { id }, data: { status: 'CANCELLED' } })
}
"""

REFUND = """export async function refund(id) {
  await prisma.order.updateMany({ where: { id, status: 'PAID' }, data: { status: 'CANCELLED' } })
}
"""


def test_a_check_before_a_status_is_set_shows_as_other_moves(git, commit):
    commit("one", {"prisma/schema.prisma": SCHEMA, "src/orders.ts": PAY + CANCEL})
    commit("two", {"src/orders.ts": PAY + CANCEL.replace("{ id }", "{ id, status: 'NEW' }")})
    lines = answer(git.root, "HEAD~1", Wanted()).splitlines()
    assert lines[0].startswith("Worth a picture")
    assert "The states of Order.status" in lines[1] and lines[1].endswith("): a status changes in another way")
    said = answer(git.root, "HEAD~1", Wanted("Order.status"))
    assert "Before: 1 move goes away." in said and "any state to CANCELLED (goes away)" in said
    assert "After: 1 new move." in said and "NEW to CANCELLED (new)" in said


def test_a_new_file_that_sets_it_first_is_still_the_same_status(git, commit):
    commit("one", {"prisma/schema.prisma": SCHEMA, "src/orders.ts": PAY})
    commit("two", {"src/a.ts": REFUND})
    said = answer(git.root, "HEAD~1", Wanted("Order.status"))
    assert "before and after" not in said, "nothing goes away, so one half shows it"
    assert "1 new move." in said and "NEW to PAID" in said and "PAID to CANCELLED (new)" in said


def test_code_that_only_moves_changes_no_state(git, commit):
    commit("one", {"prisma/schema.prisma": SCHEMA, "src/orders.ts": PAY + CANCEL})
    commit("two", {"src/orders.ts": "// Orders.\n\n" + CANCEL + PAY})
    assert "Order.status" not in answer(git.root, "HEAD~1", Wanted())
