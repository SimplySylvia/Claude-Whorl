export async function asksForAllAtOnce(users) {
  const teams = await prisma.team.findMany({ where: { id: { in: users.map((user) => user.teamId) } } })
  for (const user of users) user.team = teams.find((team) => team.id === user.teamId)
}

export async function asksForEachGroup(ids) {
  for (let i = 0; i < ids.length; i += 100) {
    keep(await prisma.user.findMany({ where: { id: { in: ids.slice(i, i + 100) } } }))
  }
}

export async function asksForEachChunk(chunks) {
  for (const ids of chunks) keep(await prisma.user.findMany({ where: { team: ids.team } }))
}

export async function findsTheFirst(names) {
  for (const name of names) {
    const user = await prisma.user.findUnique({ where: { name } })
    if (user) return user
  }
}

export async function walksDown(names) {
  let parent = null
  for (const name of names) {
    const folder = await prisma.folder.findFirst({ where: { name, parentId: parent } })
    parent = folder.id
  }
  return parent
}

export async function asksAFewThings() {
  const counts = {}
  for (const kind of ["open", "closed"]) counts[kind] = await prisma.order.count({ where: { kind } })
  return counts
}

export async function readsEachFile(files) {
  const all = []
  for (const file of files) all.push(await fs.readFile(file, "utf8"))
  return all
}

export async function savesEach(rows) {
  for (const row of rows) await prisma.row.update({ where: { id: row.id }, data: row })
}

export async function asksTheSame(rows, id) {
  for (const row of rows) row.team = await prisma.team.findUnique({ where: { id } })
}

export async function savesEachWithSql(rows) {
  for (const row of rows) {
    const sql = `
      INSERT INTO visits (id, at) VALUES ($1, $2)`
    await db.query(sql, [row.id, row.at])
    await db.query("UPDATE totals SET seen = seen + 1 WHERE id = $1", [row.id])
  }
}
