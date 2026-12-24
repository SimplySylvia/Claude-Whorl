export function depth(tree) {
  if (!tree) return 0
  return 1 + depth(tree.parent)
}

export function factorial(n) {
  return n < 2 ? 1 : n * factorial(n - 1)
}

export function stopsWhenEmpty(rows) {
  return rows.length > 0 && stopsWhenEmpty(rows.slice(1))
}

export function goesDown(node) {
  for (const child of node.children) goesDown(child)
}

export function goesDownWithMap(node) {
  return { ...node, children: node.children.map((child) => goesDownWithMap(child)) }
}

export function runsLater(id) {
  refresh(id)
  setTimeout(() => runsLater(id), 1000)
}

export function goesUp(node) {
  node.parent?.goesUp()
  if (node.parent) goesUp(node.parent)
}

export function throwsAtTheEnd(rows) {
  if (rows.length === 0) {
    throw new Error("nothing")
  }
  throwsAtTheEnd(rows.slice(1))
}

export function triesAnother(url) {
  try {
    return load(url)
  } catch {
    return triesAnother(next(url))
  }
}

export function* counts(n) {
  yield n
  yield* counts(n + 1)
}

export function isEven(n) {
  return n === 0 || isOdd(n - 1)
}

export function isOdd(n) {
  return isEven(n - 1)
}

class Child extends Parent {
  save(row) {
    super.save(row)
  }
}

export function listensOnce(bus, handler) {
  const stop = bus.on("open", () => {
    stop()
    handler()
  })
}
