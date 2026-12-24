import { useEffect, useState } from "react"
import { open, socket, watch } from "./socket"

export function start() {
  setInterval(open, 1000)
  window.addEventListener("resize", open)
}

export function Clock({ stop }) {
  const [now, setInterval] = useState(0)
  useEffect(() => {
    const timer = window.setInterval(open, 1000)
    return () => clearInterval(timer)
  }, [])
  useEffect(() => {
    window.setInterval(open, 1000)
    return stop
  }, [stop])
  return now
}

export function Size({ onChange }) {
  useEffect(() => {
    window.addEventListener("resize", onChange)
    window.addEventListener("load", () => onChange(), { once: true })
    return () => window.removeEventListener("resize", onChange)
  }, [onChange])
  useEffect(() => {
    const aborter = new AbortController()
    window.addEventListener("scroll", () => onChange(), { signal: aborter.signal })
    return () => aborter.abort()
  }, [onChange])
}

export function News({ onNews }) {
  useEffect(() => {
    socket.on("news", onNews)
    return () => {
      socket.off("news", onNews)
    }
  }, [onNews])
  useEffect(() => {
    const own = open()
    own.on("news", onNews)
  }, [onNews])
  useEffect(() => watch(onNews), [onNews])
}
