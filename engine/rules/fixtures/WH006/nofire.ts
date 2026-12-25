export function comparesEachPairOnce(rows) {
  for (let i = 0; i < rows.length; i++) {
    for (let j = i + 1; j < rows.length; j++) {
      if (rows[i].id === rows[j].id) rows[j].double = true
    }
  }
}

export function goesThroughAnotherList(orders, users) {
  for (const order of orders) order.owner = users.find((user) => user.id === order.userId)
}

export function goesThroughItsParts(groups) {
  for (const group of Object.values(groups)) {
    for (const row of Object.values(group)) row.seen = true
  }
}

export function goesTwice(rows) {
  for (const row of rows) row.a = 1
  for (const row of rows) row.b = 2
}

const KINDS = ["a", "b"]

export function goesThroughAFew(out) {
  for (const kind of KINDS) {
    for (const other of KINDS) out.push(kind + other)
  }
}

export function sameNameOnly(rows) {
  for (const row of rows) {
    const rows = row.parts
    row.first = rows.find((part) => part.first)
  }
}

export function laterOnly(rows) {
  for (const row of rows) row.onOpen = () => rows.filter((other) => other.open)
}

export function beforeTheLoop(rows) {
  for (const row of rows.filter((row) => row.open)) row.seen = true
}
