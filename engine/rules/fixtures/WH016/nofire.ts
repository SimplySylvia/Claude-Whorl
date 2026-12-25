import { log, publish, sleep } from "./queue"

export async function load(url) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await fetch(url, { signal: AbortSignal.timeout(5000) })
    } catch (error) {
      log(error)
      await sleep(100 + Math.random() * 100)
    }
  }
}

function pause(attempt) {
  return sleep(spread(100 * 2 ** attempt))
}

function spread(time) {
  return time * Math.random()
}

export async function send(message) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await publish(message)
    } catch (error) {
      log(error)
      await pause(attempt)
    }
  }
}
