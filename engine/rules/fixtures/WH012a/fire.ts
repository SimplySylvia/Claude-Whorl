import { connect, log, publish, sleep } from "./queue"

export async function start() {
  while (true) { // WH012a
    try {
      return await connect()
    } catch (error) {
      log(error)
      await sleep(1000 * Math.random())
    }
  }
}

export async function send(message) {
  let sent = false
  while (!sent) { // WH012a
    try {
      await publish(message)
      sent = true
    } catch (error) {
      log(error)
      await sleep(500)
    }
  }
}
