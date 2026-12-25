export async function asksForTheSameRate(orders) {
  for (const order of orders) {
    const rate = await fetch("https://rates.example.com/today") // WH005
    order.total = order.amount * rate.value
  }
}

export async function asksForTheSameTeam(rows, teamId) {
  for (let i = 0; i < rows.length; i++) {
    const team = await prisma.team.findUnique({ where: { id: teamId } }) // WH005
    rows[i].team = team.name
  }
}

export function readsTheSameFile(pages, place) {
  for (const page of pages) {
    const layout = fs.readFileSync(place, "utf8") // WH005
    page.html = layout.replace("{body}", page.body)
  }
}

export async function asksInSteps(rows, orgId) {
  for (const row of rows) {
    const [org] = await db.select().from(orgs).where(eq(orgs.id, orgId)) // WH005
    row.org = org
  }
}

const settings = {
  async get(orgId) {
    return prisma.settings.findFirst({ where: { orgId } })
  },
}

async function getLimits(orgId) {
  const all = await settings.get(orgId)
  return all.limits
}

export async function asksThroughAnotherFunction(rows, orgId) {
  for (const row of rows) {
    const limits = await getLimits(orgId) // WH005
    row.over = row.size > limits.size
  }
}

export async function savesSomethingElse(rows, teamId) {
  for (const row of rows) {
    const team = await prisma.team.findUnique({ where: { id: teamId } }) // WH005
    await prisma.row.update({ where: { id: row.id }, data: { team: team.name } })
  }
}
