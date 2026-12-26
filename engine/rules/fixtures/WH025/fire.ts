// Queries by columns that no index starts with.
// file: schema.prisma
model Order {
  id         String   @id
  number     Int      @unique
  shopId     String   @map("shop_id")
  customerId String
  paid       Boolean
  createdAt  DateTime
  shop       Shop     @relation(fields: [shopId], references: [id])

  @@index([shopId, customerId])
}

model Shop {
  id     String  @id
  name   String
  orders Order[]
}
// file: fire.ts
export const ordersOf = (customerId) => prisma.order.findMany({ where: { customerId } }) // WH025

export const newOrders = async (since) => {
  return db.order.count({ where: { createdAt: { gte: since }, paid: true } }) // WH025
}

export function forget(name) {
  return this.prisma.shop.deleteMany({ where: { 'name': { in: [name] } } }) // WH025
}

export const again = (customerId) => prisma.order.count({ where: { customerId } })
