import { useState } from "react"
import { load } from "./api"

export function usePeople() {
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)
  const [people, setPeople] = useState([])
  async function refresh() {
    setLoading(true) // WH030
    setFailed(false)
    try {
      setPeople(await load("people"))
      setLoading(false)
    } catch {
      setLoading(false)
      setFailed(true)
    }
  }
  return { loading, failed, people, refresh }
}

export class Player {
  private playing = false
  private paused = false

  play() {
    this.playing = true // WH030
    this.paused = false
  }

  pause() {
    this.playing = false
    this.paused = true
  }
}

export function Toolbar() {
  const [sharing, setSharing] = useState(false)
  const [moving, setMoving] = useState(false)
  const [renaming, setRenaming] = useState<boolean>()
  const close = () => {
    if (sharing || moving || renaming) return // WH030
    load("toolbar")
  }
  return { close, share: () => setSharing(true), move: () => setMoving(true), rename: () => setRenaming(true) }
}
