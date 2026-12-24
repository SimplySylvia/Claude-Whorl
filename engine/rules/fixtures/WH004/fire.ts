// In each of these some code in the loop can never run.

export function countsTooLate(rows) {
  let done = 0
  for (const row of rows) {
    if (row.old) {
      continue // WH004
      done++
    }
    save(row)
  }
  return done
}

export function leavesOnBothSides(rows) {
  for (const row of rows) {
    if (row.old) {
      return row
    } else {
      throw new Error('new')
    } // WH004
    save(row)
  }
}

export function isSwitchedOff(rows) {
  for (const row of rows) {
    if (false && row.old) { // WH004
      drop(row)
    }
    save(row)
  }
}

export function hasAnElseForNothing(rows) {
  for (const row of rows) {
    if (row.old || true) { // WH004
      save(row)
    } else {
      drop(row)
    }
  }
}

export function failsEitherWay(rows) {
  for (const row of rows) {
    try {
      return save(row)
    } catch (error) {
      throw error
    } // WH004
    count(row)
  }
}
