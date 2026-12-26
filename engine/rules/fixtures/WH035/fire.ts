// Code that asks for a status that nothing sets.
// file: schema.prisma
enum ParcelStatus {
  PACKED
  SENT
  RETURNED
  LOST
}

model Parcel {
  id     String       @id
  status ParcelStatus @default(PACKED)
}
// file: fire.ts
export async function sendParcel(id) {
  await prisma.parcel.update({ where: { id, status: 'PACKED' }, data: { status: 'SENT' } })
}

export async function takeParcelBack(id) {
  const parcel = await prisma.parcel.findUnique({ where: { id } })
  if (parcel.status === ParcelStatus.LOST) return refundParcel(parcel) // WH035
  await prisma.parcel.update({ where: { id }, data: { status: ParcelStatus.SENT } })
}

export const parcelsToCheck = () => prisma.parcel.findMany({ where: { status: 'RETURNED' } }) // WH035
