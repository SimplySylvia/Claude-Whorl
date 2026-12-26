// Statuses whose time is set, comes from elsewhere, or doesn't belong to them.
// file: schema.prisma
model Badge {
  id        String   @id
  status    String
  printedAt DateTime @default(now())
}
// file: nofire.ts
export async function shipBox(id) {
  await prisma.box.update({ where: { id }, data: { status: 'SHIPPED', shippedAt: new Date() } })
}

export async function shipAgain(id, more) {
  await prisma.box.update({ where: { id }, data: { status: 'SHIPPED', ...more } })
}

export async function keepShipped(id) {
  await prisma.box.updateMany({ where: { id, shippedAt: { not: null } }, data: { status: 'SHIPPED' } })
}

export async function loseBox(id) {
  await prisma.box.update({ where: { id }, data: { status: 'LOST' } })
}

export async function printBadge(id) {
  await prisma.badge.create({ data: { id, status: 'PRINTED', printedAt: new Date() } })
  await prisma.badge.create({ data: { id: id + 1, status: 'PRINTED' } })
}

export async function pauseShow(id) {
  await prisma.show.update({ where: { id }, data: { status: 'PAUSED' } })
}
