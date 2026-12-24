import { useEffect, useState } from "react"
import { socket } from "./socket"

export function Clock() {
  const [now, setNow] = useState(0)
  useEffect(() => {
    setInterval(() => setNow(Date.now()), 1000) // WH017
  }, [])
  return now
}

export function Size({ onChange }) {
  useEffect(() => {
    window.addEventListener("resize", () => onChange()) // WH017
    return () => window.removeEventListener("resize", () => onChange())
  }, [onChange])
}

export function Keys({ onKey }) {
  useEffect(() => {
    document.addEventListener("keydown", onKey) // WH017
  }, [onKey])
}

export function News({ onNews }) {
  useEffect(() => {
    socket.on("news", onNews) // WH017
  }, [onNews])
}
