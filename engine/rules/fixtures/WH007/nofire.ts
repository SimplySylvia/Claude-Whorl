export async function saysSoAfter(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await store.save(row)
    } catch {}
  }
  throw new Error("not saved")
}

export async function givesBackWhetherItWorked(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return true
    } catch {}
  }
  return false
}

export async function logs(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return
    } catch (e) {
      logger.warn("save failed", e)
    }
  }
}

export async function throwsTheLastOne(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return
    } catch (e) {
      if (attempt === 2) throw e
    }
  }
}

export async function keepsIt(row) {
  let failed
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return
    } catch (e) {
      failed = e
    }
  }
  row.failed = failed
}

export async function skipsBadRows(rows) {
  for (const row of rows) {
    try {
      row.data = JSON.parse(row.text)
    } catch {}
  }
}
