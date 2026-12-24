export function dropsOneAndStops(rows, id) {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i].id === id) {
      rows.splice(i, 1)
      break
    }
  }
}

export function dropsOneAndReturns(rows, id) {
  for (const row of rows) {
    if (row.id === id) return rows.splice(rows.indexOf(row), 1)
  }
}

export function stepsBack(rows) {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i].old) {
      rows.splice(i, 1)
      i--
    }
  }
}

export function goesBackwards(rows) {
  for (let i = rows.length - 1; i >= 0; i--) {
    if (rows[i].old) rows.splice(i, 1)
  }
}

export function goesOverACopy(rows) {
  for (const row of [...rows]) {
    if (row.old) rows.splice(rows.indexOf(row), 1)
  }
}

export function putsAnotherInItsPlace(rows) {
  for (let i = 0; i < rows.length; i++) {
    rows.splice(i, 1, tidy(rows[i]))
  }
}

export function dropsLaterDoubles(rows) {
  for (let i = 0; i < rows.length; i++) {
    for (let j = rows.length - 1; j > i; j--) {
      if (rows[j].id === rows[i].id) rows.splice(j, 1)
    }
  }
}

export function addsWorkAsItGoes(folders) {
  for (const folder of folders) folders.push(...inside(folder))
}

export function changesAnotherOfTheSameName(rows) {
  for (const row of rows) {
    const rows = row.parts
    rows.shift()
  }
}

export function handsOutTheChange(rows) {
  for (const row of rows) {
    row.onRemove(() => rows.splice(rows.indexOf(row), 1))
  }
}

export function takesASetApart(seen: Set<string>) {
  for (const id of seen) seen.delete(id)
}

export function startsOver(rows) {
  for (const row of rows) {
    rows = rows.slice()
    rows.shift()
  }
}
