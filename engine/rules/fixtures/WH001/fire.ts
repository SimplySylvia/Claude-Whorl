// Each of these runs until something outside stops it.

export async function pullJobs(queue) {
  while (true) { // WH001
    const job = await queue.pull()
    if (!job) continue
    try {
      await handle(job)
    } catch (error) {
      log(error)
    }
  }
}

export function countForever() {
  for (let i = 0; ; i++) { // WH001
    log(i)
  }
}

export function leavesOnlyTheInnerLoop(rows) {
  do { // WH001
    for (const row of rows) {
      if (row.done) break
    }
  } while (true)
}

export function throwsIntoItsOwnCatch() {
  while (1) { // WH001
    try {
      throw new Error('again')
    } catch {
      log('again')
    }
  }
}

export function returnsFromACallback(rows) {
  while (true) { // WH001
    rows.forEach((row) => {
      return row
    })
  }
}
