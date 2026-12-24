import { connect, log, now, refresh, sleep } from "./queue"

export async function counted() {
  let tries = 0
  while (true) {
    try {
      return await connect()
    } catch (error) {
      tries += 1
      if (tries > 5) throw error
      await sleep(1000)
    }
  }
}

export async function timed(limit) {
  const start = now()
  while (true) {
    try {
      return await connect()
    } catch (error) {
      const passed = now() - start
      if (passed > limit) throw error
      await sleep(1000)
    }
  }
}

export async function once() {
  let refreshed = false
  while (true) {
    try {
      return await connect()
    } catch (error) {
      if (!refreshed) {
        refreshed = true
        await refresh()
        continue
      }
      throw error
    }
  }
}

export class Worker {
  closed = false

  async run() {
    while (!this.closed) {
      try {
        await connect()
      } catch (error) {
        log(error)
        await sleep(1000)
      }
    }
  }
}
