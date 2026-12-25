import { useEffect, useState } from "react"
import { load } from "./api"

export function Count() {
  const [count, setCount] = useState(0)
  useEffect(() => {
    setCount(count + 1) // WH018
  }, [count])
  return count
}

export function Draws() {
  const [draws, setDraws] = useState(0)
  useEffect(() => {
    setDraws((last) => last + 1) // WH018
  })
  return draws
}

export function Items() {
  const [items, setItems] = useState([])
  useEffect(() => {
    setItems(items.filter(Boolean)) // WH018
  }, [items])
  return items
}

export function People() {
  const [people, setPeople] = useState([])
  useEffect(() => {
    async function get() {
      setPeople(await load("people")) // WH018
    }
    get()
  }, [people])
  return people
}
