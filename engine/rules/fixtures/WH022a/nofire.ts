import { files, prisma } from "./store"

async function tell(id) {
  await files.send(id)
}

function count(id) {
  return id
}

export async function waits(ids) {
  for (const id of ids) {
    await prisma.message.update({ where: { id }, data: { read: true } })
    count(id)
  }
  await Promise.all(ids.map(async (id) => {
    await tell(id)
  }))
  ids.forEach((id) => count(id))
}

export function onPurpose(ids) {
  for (const id of ids) {
    void tell(id)
    tell(id).catch(console.error)
  }
}

export async function collects(ids) {
  const all = []
  for (const id of ids) {
    all.push(tell(id))
  }
  await Promise.all(all)
}

async function catches(id) {
  if (!id) return
  try {
    await files.send(id)
  } catch (error) {
    console.error(error)
  }
}

export function startsAll(ids) {
  for (const id of ids) {
    catches(id)
  }
}
