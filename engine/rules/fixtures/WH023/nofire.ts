import { load, renew, sleep } from "./api"

const HOUR = 60 * 60 * 1000

export function careful(id, show) {
  let busy = false
  return setInterval(async () => {
    if (busy) return
    busy = true
    show(await load(id))
    busy = false
  }, 2000)
}

export function newest(id, show) {
  let last
  return setInterval(async () => {
    last?.abort()
    last = new AbortController()
    show(await load(id, last.signal))
  }, 2000)
}

export function seldom(id, show) {
  setInterval(async () => show(await load(id)), HOUR)
  setInterval(() => show(Date.now()), 1000)
}

export async function ready(id) {
  for (let tries = 0; tries < 10; tries++) {
    if ((await load(id)) === "ready") return
    await sleep(1000)
  }
}

export async function timed(id, limit) {
  const end = Date.now() + limit
  while ((await load(id)) !== "ready") {
    if (Date.now() > end) throw new Error("too slow")
    await sleep(1000)
  }
}

export async function keep(id, signal) {
  let kept = true
  while (kept && !signal.aborted) {
    kept = await renew(id)
    await sleep(1000)
  }
}
