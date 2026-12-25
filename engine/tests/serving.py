"""The small repo that the tests of Claude's tools ask about."""

CODE = {
    "src/mail.ts": """export function send(order) {
  return post(order)
}
export class Box {
  close() { return 1 }
}
export class Door {
  close() { return 2 }
}
""",
    "src/orders.ts": """import { send } from "./mail"
export async function tell(orders) {
  for (const order of orders) {
    await prisma.order.findUnique({ where: { id: order.id } })
    await send(order)
  }
}
export function start(all) {
  all.map((orders) => tell(orders))
  all.tell()
}
""",
}
"""What each file holds, by its path."""
