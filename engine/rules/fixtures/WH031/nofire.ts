import { useState } from "react"
import { send, resend } from "./api"

export function useChat() {
  const [waiting, setWaiting] = useState(false)
  const [failed, setFailed] = useState(false)
  async function say(text: string) {
    setFailed(false)
    setWaiting(true)
    const { error } = await send(text)
    if (error) {
      setWaiting(false)
      setFailed(true)
    }
  }
  function clear() {
    setWaiting(false)
    setFailed(false)
  }
  // It looks first
  async function again() {
    if (failed) return
    setWaiting(true)
    await resend()
    setWaiting(false)
  }
  // It says so when the request is done
  function later() {
    setWaiting(true)
    resend()
      .catch(() => setFailed(true))
      .finally(() => setWaiting(false))
  }
  // Turning one off is never a contradiction
  function calm() {
    setWaiting(false)
  }
  return { waiting, failed, say, clear, again, later, calm }
}

// Both can be on
export function usePreview() {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  function show() {
    setOpen(true)
    setLoading(true)
  }
  function hide() {
    setOpen(false)
    setLoading(true)
  }
  function done() {
    setOpen(true)
    setLoading(false)
  }
  return { open, loading, show, hide, done, load: () => setLoading(true) }
}
