export function skips(rows) {
  for (const row of rows) {
    if (row.old) continue
    save(row)
  }
}

export function breaksAfterReturning(rows) {
  for (const row of rows) {
    switch (row.kind) {
      case 'a':
        return row
        break
      case 'b':
        save(row)
        break
      default:
        drop(row)
    }
    count(row)
  }
}

export function alwaysCleansUp(rows) {
  for (const row of rows) {
    try {
      return save(row)
    } finally {
      close(row)
    }
  }
}

export function usesAFunctionFromBelow(rows) {
  for (const row of rows) {
    return show(row)
    function show(one) {
      return one.name
    }
  }
}

export function saysItCannotHappen(rows) {
  for (const row of rows) {
    if (row.old) return 1
    else return 2
    throw new Error('unreachable')
  }
}

const DEBUG = false
export function hasASwitchWithAName(rows) {
  for (const row of rows) {
    if (DEBUG) console.log(row)
    if (true) save(row)
  }
}

export function leavesABlockByItsLabel(rows) {
  for (const row of rows) {
    found: {
      if (row.old) break found
      return row
    }
    save(row)
  }
}

export function caseWithNoDefault(rows) {
  for (const row of rows) {
    switch (row.kind) {
      case 'a':
        return 1
      case 'b':
        return 2
    }
    save(row)
  }
}
