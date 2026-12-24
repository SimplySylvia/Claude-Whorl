// Each of these skips an item, or does one twice, because the list moves under the loop.

export function dropsTheOld(rows: Row[]) {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i].old) rows.splice(i, 1) // WH003
  }
}

export function dropsByLookingUp(rows: Row[]) {
  for (const row of rows) {
    if (row.old) {
      rows.splice(rows.indexOf(row), 1) // WH003
    }
  }
}

export function dropsByEntry(rows: Row[]) {
  for (const [i, row] of rows.entries()) {
    if (row.old) rows.splice(i, 1) // WH003
  }
}

export class Queue {
  waiting: Job[] = []

  run() {
    for (const job of this.waiting) {
      job.start()
      this.waiting.shift() // WH003
    }
  }
}

export function leavesOnlyTheInnerLoop(rows, names) {
  for (const row of rows) {
    for (const name of names) {
      if (row.name === name) {
        rows.splice(rows.indexOf(row), 1) // WH003
        break
      }
    }
  }
}

export function mayTakeAnything(rows, at) {
  for (const row of rows) {
    if (row.old) rows.splice(at(row), 1) // WH003
  }
}

export function mayGoRoundBeforeItLeaves(rows) {
  for (const row of rows) {
    if (row.old) rows.splice(rows.indexOf(row), 1) // WH003
    if (row.busy) continue
    return row
  }
}
