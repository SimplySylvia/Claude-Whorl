import { checkMoved, find, list, redis } from "./api"

export async function compares() {
  let cursor
  while (true) {
    const page = await list({ cursor })
    if (page.nextCursor === cursor) return
    cursor = page.nextCursor
  }
}

export async function checksElsewhere() {
  let cursor
  do {
    const page = await list({ cursor })
    checkMoved(cursor, page.nextCursor)
    cursor = page.nextCursor ?? undefined
  } while (cursor)
}

export async function counts() {
  let cursor
  for (let page = 0; page < 100; page++) {
    const answer = await list({ cursor })
    cursor = answer.nextCursor
    if (!cursor) break
  }
}

export async function fills() {
  const pages = []
  let cursor
  do {
    const page = await list({ cursor })
    pages.push(page)
    cursor = page.nextCursor
  } while (cursor && pages.length < 10)
}

export async function byLastRow() {
  let after
  while (true) {
    const rows = await find({ after })
    if (rows.length === 0) return
    after = rows.at(-1).id
  }
}

export async function scan() {
  let cursor = "0"
  do {
    const [nextCursor, keys] = await redis.scan(cursor)
    keys.forEach(console.log)
    cursor = nextCursor
  } while (cursor !== "0")
}
