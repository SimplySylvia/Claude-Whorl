// In each of these the condition reads something that stays the same for as long as the loop runs.

export function forgetsToMoveOn(node) {
  while (node) { // WH002
    visit(node)
  }
}

export function countsTheWrongThing(rows: string[], total: number) {
  let done = 0
  for (let i = 0, j = 0; i < total; j++) { // WH002
    done += rows[j].length
  }
  return done
}

export function forgetsToCount(limit: number) {
  let i = 0
  while (i < limit) { // WH002
    save(i)
  }
}

export function fillsWithoutCounting(row: number[], width) {
  let i = 0
  while (i < width) { // WH002
    row[i] = 0
  }
}

export async function waitsForAFlagNobodySets() {
  let ready = false
  while (!ready) { // WH002
    await sleep(100)
  }
}

export function changesItTooLate(limit: number) {
  let tries = 0
  do { // WH002
    attempt()
  } while (tries < limit)
  tries++
}

export function hasTwoCountersWithOneName(rows, size) {
  rows.forEach(() => {
    let i = 0
    i++
  })
  for (let i = 0; i < size; size) { // WH002
    save(i, size)
  }
}
