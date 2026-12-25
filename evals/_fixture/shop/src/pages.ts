import { ordersPage } from "./orders"
import { topRegions } from "./regions"

/** The first page of the shop's back office. */
export async function home(shopId: string) {
  const [orders, regions] = await Promise.all([ordersPage(shopId), topRegions()])
  return { orders: orders.slice(0, 5), regions }
}

/** The list that support staff download. */
export async function download(shopId: string) {
  const rows = await ordersPage(shopId)
  return rows.map((row) => `${row.number},${row.name}`).join("\n")
}
