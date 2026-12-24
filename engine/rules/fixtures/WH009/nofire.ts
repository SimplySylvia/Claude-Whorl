import { bus, route, column } from "./app"

function onOpen() {}

bus.on("open", onOpen)

function helper() {}

export { helper }

const main = () => 1

export default main

export function used() {
  return inner()
  function inner() {
    return 1
  }
}

const later = () => 2

export const table = { later }

class Shape {
  @column() private made() {}

  private circle() {}

  private square() {}

  draw(kind) {
    return this[kind]()
  }

  size() {
    return 1
  }

  private get wide() {
    return true
  }
}

route(Shape)

class Reader {
  private read() {}

  start() {
    setInterval(this.read, 1000)
  }
}

route(Reader)

function _kept() {}

declare function outside(): void
