// Each of these can end.

export async function returnsWhenEmpty(queue) {
  while (true) {
    const job = await queue.pull()
    if (!job) return
    await handle(job)
  }
}

export function breaks(rows) {
  for (;;) {
    if (rows.length === 0) break
    rows.pop()
  }
}

export function leavesBothLoops(rows) {
  outer: while (true) {
    for (const row of rows) {
      if (row.done) break outer
    }
  }
}

export function returnsFromTheInnerLoop(rows) {
  while (true) {
    for (const row of rows) {
      if (row.done) return row
    }
  }
}

export function throwsOutOfTheCatch() {
  while (true) {
    try {
      step()
    } catch (error) {
      throw error
    }
  }
}

export function hasACondition(state) {
  while (state.running) {
    step()
  }
}

// The code that reads from a generator decides when it stops.
export function* everyNumber() {
  for (let i = 0; ; i++) {
    yield i
  }
}

export function endsTheProgram() {
  while (true) {
    if (step()) process.exit(0)
  }
}
