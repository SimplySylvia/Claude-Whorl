import { running } from './state'

export function movesOn(node) {
  while (node) {
    visit(node)
    node = node.next
  }
}

export function counts(limit: number) {
  for (let i = 0; i < limit; i++) save(i)
}

export function swaps(a: number, b: number) {
  while (b) {
    ;[a, b] = [b, a % b]
  }
  return a
}

export function countsInTheCondition(n: number) {
  while (n--) save(n)
}

export async function aCallbackSetsIt(stream) {
  let open = true
  stream.on('end', () => {
    open = false
  })
  while (open) {
    await sleep(100)
  }
}

let busy = false
export async function anotherCallSetsIt() {
  while (busy) {
    await sleep(10)
  }
  busy = true
  await work()
  busy = false
}

// A Date changes inside, and the variable stays the same.
export function goesThroughDays(day: Date, end: Date) {
  while (day <= end) {
    save(day)
    day.setDate(day.getDate() + 1)
  }
}

export function handsItOver(day, end) {
  while (day < end) {
    addOneDay(day)
  }
}

export function changesItByAnotherName(day, end) {
  const today = day
  while (day < end) {
    today.setDate(today.getDate() + 1)
  }
}

export function readsAField(queue) {
  while (queue.length) queue.shift()
}

export async function readsAnImport() {
  while (running) {
    await sleep(10)
  }
}

export function endsInItsBody(enabled: boolean, rows) {
  while (enabled) {
    if (!rows.pop()) break
  }
}

export function setsItWithVar(first) {
  var row = first
  while (row) {
    var row = next()
  }
}

export function setsItInAnInnerLoop(rows) {
  let row
  do {
    for (row of rows) save(row)
  } while (!row)
}

// The code that reads from a generator decides when it stops.
export function* repeats(value) {
  while (value) {
    yield value
  }
}

export async function aCallbackWithABlockSetsIt(stream) {
  let open = true
  stream.on('end', (error) => {
    if (error) {
      let open = false
      save(open)
    }
    open = false
  })
  while (open) {
    await sleep(100)
  }
}

export async function aListenerWithAnOldParameterSetsIt(stream) {
  let done = false
  stream.on('end', result => {
    done = result
  })
  while (!done) await sleep(100)
}
