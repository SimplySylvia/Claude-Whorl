import { chunk, limit, prisma } from "./store"

const KINDS = ["day", "week"]

export async function few() {
  await Promise.all(KINDS.map((kind) => fetch(`/stats/${kind}`)))
  await Promise.all(["a", "b"].map((name) => fetch(name)))
}

export async function limited(urls) {
  await Promise.all(urls.map((url) => limit(() => fetch(url))))
}

export async function inParts(rows) {
  for (const part of chunk(rows, 50)) {
    await Promise.all(part.map((row) => prisma.row.create({ data: row })))
  }
}

export async function oneConnection(rows, tx) {
  await Promise.all(rows.map((row) => tx.row.create({ data: row })))
}

export async function onlyCounts(rows) {
  return Promise.all(rows.map(async (row) => row.count + 1))
}
