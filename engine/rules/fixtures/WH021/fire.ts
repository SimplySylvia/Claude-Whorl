import { list, send } from "./api"

export async function everything() {
  const all = []
  let cursor
  do {
    const page = await list({ cursor })
    all.push(...page.items)
    cursor = page.nextCursor ?? undefined // WH021
  } while (cursor)
  return all
}

export async function keepsTheAnswer() {
  let page = await list({})
  while (page.next) {
    page = await list({ after: page.next }) // WH021
  }
}

export async function builtFirst() {
  let token
  do {
    const command = { bucket: "files", token }
    const answer = await send(command)
    token = answer.nextToken // WH021
  } while (token)
}
