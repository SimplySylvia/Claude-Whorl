import { log, publish, sleep } from "./queue"

export async function load(url) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await fetch(url) // WH016
    } catch (error) {
      log(error)
      await sleep(100 + Math.random() * 100)
    }
  }
}

export async function send(message) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await publish(message)
    } catch (error) {
      log(error)
      await sleep(100 * 2 ** attempt) // WH016
    }
  }
}
