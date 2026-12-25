export async function saves(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return
    } catch {} // WH007
  }
}

export async function connects() {
  while (true) {
    try {
      await client.connect()
      break
    } catch (e) { // WH007
      await sleep(1000)
    }
  }
}

export async function countsDown(row) {
  let tries = 5
  while (tries > 0) {
    try {
      await store.save(row)
      break
    } catch (e) { // WH007
      tries--
    }
  }
}
