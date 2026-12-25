export function marksDoubles(rows) {
  for (const row of rows) {
    for (const other of rows) { // WH006
      if (other !== row && other.id === row.id) row.double = true
    }
  }
}

export function findsTheParent(rows) {
  for (let i = 0; i < rows.length; i++) {
    const parent = rows.find((row) => row.id === rows[i].parentId) // WH006
    rows[i].path = parent ? parent.name : ""
  }
}

export function countsAlike(cart) {
  for (const item of cart.items) {
    for (let j = 0; j < cart.items.length; j++) { // WH006
      if (cart.items[j].kind === item.kind) item.alike += 1
    }
  }
}
