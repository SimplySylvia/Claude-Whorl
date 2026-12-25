import { db } from "./db"

/** The orders page: every order of a shop, with its customer. */
export async function ordersPage(shopId: string) {
  const orders = await db.order.findMany({ where: { shopId } })
  const rows = []
  for (const order of orders) {
    const customer = await db.customer.findUnique({ where: { id: order.customerId } })
    rows.push({ number: order.number, name: customer?.name ?? "Unknown" })
  }
  return rows
}
