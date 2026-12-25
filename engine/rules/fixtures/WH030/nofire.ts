import { useState } from "react"
import { load } from "./api"

// Each goes its own way
export function useSettings() {
  const [dark, setDark] = useState(false)
  const [wide, setWide] = useState(true)
  return { dark, wide, darken: () => setDark(true), widen: () => setWide(true), both: dark && wide }
}

// The same reset, twice
export function useForm() {
  const [logo, setLogo] = useState(true)
  const [footer, setFooter] = useState(false)
  function reset() {
    setLogo(true)
    setFooter(false)
  }
  function removeAll() {
    load("remove")
    setLogo(true)
    setFooter(false)
  }
  return { logo, footer, reset, removeAll, toggle: (on: boolean) => setLogo(on) }
}

// Both can be on: the preview opens while it loads
export function usePreview() {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  async function show() {
    setOpen(true)
    setLoading(true)
    await load("preview")
    setLoading(false)
  }
  function hide() {
    setOpen(false)
    setLoading(true)
  }
  return { open, loading, show, hide }
}

// Not flags: a condition over other values
export function canSend(user, text, busy) {
  const [draft, setDraft] = useState("")
  if (user && text && !busy && draft) return true
  setDraft(text)
  return false
}
