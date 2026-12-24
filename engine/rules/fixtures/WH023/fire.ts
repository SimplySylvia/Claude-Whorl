import { load, sleep } from "./api"

export function watch(id, show) {
  const poll = async () => {
    const status = await load(id)
    show(status)
  }
  return setInterval(() => void poll(), 2000) // WH023
}

export function watchHere(id, show) {
  return setInterval(async () => { // WH023
    show(await load(id))
  }, 5 * 1000)
}

export async function ready(id) {
  let status = "started"
  while (status !== "ready") { // WH023
    status = await load(id)
    if (status === "failed") throw new Error("failed")
    await sleep(10000)
  }
}
