import { prisma } from "./store"

export async function check(urls) {
  return Promise.all(urls.map((url) => fetch(url))) // WH022c
}

export async function save(rows) {
  await Promise.allSettled( // WH022c
    rows.map(async (row) => {
      await prisma.row.create({ data: row })
    }),
  )
}
