import { files, prisma } from "./store"

export async function removeAll(paths) {
  paths.forEach(async (path) => { // WH022a
    await files.remove(path)
  })
  return "done"
}

export async function markAll(ids) {
  for (const id of ids) {
    prisma.message.update({ where: { id }, data: { read: true } }) // WH022a
  }
}

async function tell(id) {
  await files.send(id)
}

export async function tellAll(ids) {
  for (const id of ids) {
    tell(id) // WH022a
  }
}
