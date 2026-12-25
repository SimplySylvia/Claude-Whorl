export function depth(tree) {
  return 1 + depth(tree.parent) // WH008
}

export function total(rows) {
  const first = rows[0]
  if (first.open) {
    return first.size + total(rows.slice(1)) // WH008
  } else {
    return total(rows.slice(1))
  }
}

export async function polls(id) {
  await sleep(1000)
  await refresh(id)
  await polls(id) // WH008
}

export function isEven(n) {
  return !isOdd(n - 1) // WH008
}

export function isOdd(n) {
  return !isEven(n - 1)
}

class Walk {
  next(node) {
    this.seen.push(node)
    this.next(node.next) // WH008
  }
}
