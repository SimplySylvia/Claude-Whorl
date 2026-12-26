// Queries that an index can answer, or whose condition doesn't say enough.
// file: schema.prisma
model Order {
  id         String   @id
  number     Int      @unique
  shopId     String
  customerId String
  paid       Boolean
  note       String?
  state      State
  lines      Line[]

  @@index([customerId(sort: Desc), paid])
  @@unique([shopId, number])
}

model Line {
  id      String @id
  orderId String
  order   Order  @relation(fields: [orderId], references: [id])

  @@index(fields: [orderId])
}

enum State {
  open
  closed
}
// file: nofire.ts
export const byKey = (id) => prisma.order.findFirst({ where: { id } })
export const byNumber = (number) => prisma.order.findFirst({ where: { number, note: 'x' } })
export const ofCustomer = (customerId) => prisma.order.findMany({ where: { customerId, note: 'x' } })
export const ofShop = (shopId) => prisma.order.count({ where: { shopId } })
export const linesOf = (orderId) => prisma.line.findMany({ where: { orderId } })

// Two values tell few rows apart, and an index wouldn't help much.
export const open = () => prisma.order.findMany({ where: { state: 'open', paid: false } })

// It has to look at every row anyway.
export const search = (note) => prisma.order.findMany({ where: { note: { contains: note } } })

// More than columns, or not written out.
export const either = (note) => prisma.order.findMany({ where: { OR: [{ note }, { number: 1 }] } })
export const withLines = (id, note) => prisma.order.findMany({ where: { note, lines: { some: { id } } } })
export const some = (where) => prisma.order.findMany({ where })
export const more = (where, note) => prisma.order.findMany({ where: { note, ...where } })
export const all = () => prisma.order.findMany({ where: {} })

// Not a table of the schema.
export const other = (note) => prisma.parcel.findMany({ where: { note } })
