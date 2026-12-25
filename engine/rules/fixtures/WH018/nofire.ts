import { useEffect, useState } from "react"
import { load } from "./api"

export function Open() {
  const [open, setOpen] = useState(true)
  useEffect(() => {
    setOpen(false)
  }, [open])
  return open
}

export function Count({ most }) {
  const [count, setCount] = useState(0)
  useEffect(() => {
    if (count < most) setCount(count + 1)
  }, [count, most])
  useEffect(() => {
    if (count >= most) return
    setCount(count + 1)
  }, [count, most])
  useEffect(() => {
    const timer = setTimeout(() => setCount(count - 1), 1000)
    return () => clearTimeout(timer)
  }, [count])
  return count
}

export function Items({ given }) {
  const [items, setItems] = useState([])
  useEffect(() => {
    setItems(given.filter(Boolean))
  }, [given])
  useEffect(() => {
    load("items").then((all) => setItems([...all]))
  }, [])
  return items
}

export function Other({ setCount }) {
  const [count] = useState(0)
  useEffect(() => {
    setCount(count + 1)
  }, [count])
}
