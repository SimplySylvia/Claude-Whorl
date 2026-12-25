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
  async function again() {
    setWaiting(true) // WH031
    await resend()
    setWaiting(false)
  }
  return { waiting, failed, say, clear, again }
}

export class Player {
  private playing = false
  private paused = false

  play() {
    this.playing = true
    this.paused = false
  }

  pause() {
    this.playing = false
    this.paused = true
  }

  stop() {
    this.playing = false
    this.paused = false
  }

  skip() {
    this.playing = true // WH031
  }
}
