import { save } from "./store"

function total(rows) { // WH009
  return rows.length
}

const tidy = (row) => row.trim() // WH009

function walk(node) { // WH009
  node.children.forEach(walk)
}

export class Cart {
  add(item) {
    save(item)
  }

  private empty() { // WH009
    this.items = []
  }

  #count() { // WH009
    return this.items.length
  }
}
