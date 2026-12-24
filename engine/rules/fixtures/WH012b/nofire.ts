import { charge, insert, isTaken, log, sleep } from "./billing"

export async function waits(id) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await charge(id)
    } catch (error) {
      log(error)
      await new Promise((done) => setTimeout(done, 100 * 2 ** attempt))
    }
  }
}

export async function waitsFirst(id) {
  for (let attempt = 0; attempt < 3; attempt++) {
    if (attempt > 0) await sleep(100)
    try {
      return await charge(id)
    } catch (error) {
      log(error)
    }
  }
}

export async function anotherName(name) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const slug = `${name}-${attempt}`
    try {
      return await insert(slug)
    } catch (error) {
      log(error)
    }
  }
}

export async function oneKindOfError(name) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await insert(name)
    } catch (error) {
      if (!isTaken(error)) throw error
    }
  }
}
