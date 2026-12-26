"""What WH035 takes for a question about a status, and what for the status of something else."""

import pytest

from looking import saw


@pytest.mark.parametrize(("code", "asks"), [
    ("if (order.status === 'PAID') go()", [('"PAID"', None, "order.status")]),
    ("if (this.order!.status !== OrderStatus.PAID) go()", [('"PAID"', "OrderStatus", "order.status")]),
    ("switch (orderStatus) { case 'PAID': go() }", [('"PAID"', None, "orderStatus")]),
    ("prisma.order.count({ where: { status: 'PAID' } })", [('"PAID"', None, "order.status")]),
    ("load().status === 'PAID'", [('"PAID"', None, "status")]),
    ("order.kind === 'PAID'", []),
    ("order.status === wanted", []),
    ("order.status = 'PAID'", []),
])  # fmt: skip
def test_it_reads_what_is_asked(code, asks):
    found = saw("WH035", f"export function f(order, orderStatus, wanted) {{ {code} }}")
    assert [(clue["asks"], clue["enum"], clue["of"]) for clue in found] == asks
