// Statuses that may be set after all, or that are another status.
// file: schema.prisma
enum CrateStatus {
  FULL
  EMPTY
  BROKEN
}

enum PalletStatus {
  STACKED
  LOADED
  DROPPED
}

enum TruckStatus {
  PARKED
  DRIVING
  STUCK
}

model Crate {
  id      String      @id
  status  CrateStatus @default(EMPTY)
}

model Pallet {
  id      String       @id
  status  PalletStatus @default(STACKED)
  truckId String
  truck   Truck        @relation(fields: [truckId], references: [id])
}

model Truck {
  id      String      @id
  status  TruckStatus @default(PARKED)
  pallets Pallet[]
}
// file: nofire.ts
export async function fillCrate(id, rest) {
  await prisma.crate.update({ where: { id }, data: { status: 'FULL' } })
  await prisma.crate.update({ where: { id }, data: { ...rest } })
}

export const brokenCrates = () => prisma.crate.findMany({ where: { status: 'BROKEN' } })

export async function loadPallet(id) {
  await prisma.pallet.update({ where: { id }, data: { status: 'LOADED' } })
}

export async function emptyTruck(id) {
  await prisma.truck.update({ where: { id }, data: { status: 'DRIVING', pallets: { updateMany: { where: {}, data: { status: 'DROPPED' } } } } })
}

export const droppedPallets = () => prisma.pallet.findMany({ where: { status: 'DROPPED' } })

export const isStuck = (elevator) => elevator.status === 'STUCK'
