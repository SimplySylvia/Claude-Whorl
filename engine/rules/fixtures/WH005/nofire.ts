export async function asksForEach(orders) {
  for (const order of orders) {
    order.rate = await fetch(`https://rates.example.com/${order.currency}`)
  }
}

export async function asksOnceBefore(rows, teamId) {
  const team = await prisma.team.findUnique({ where: { id: teamId } })
  for (const row of rows) row.team = team.name
}

export async function goesOverTheAnswer(teamId) {
  for (const user of await prisma.user.findMany({ where: { teamId } })) greet(user)
}

export async function triesAgain(url) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const answer = await fetch(url)
    if (answer.ok) return answer
  }
}

export async function takesBatches(limit) {
  while (true) {
    const rows = await prisma.job.findMany({ where: { done: false }, take: limit })
    if (rows.length === 0) break
    await finish(rows)
  }
}

export async function looksAgainAfterAChange(items, orderId) {
  for (const item of items) {
    await prisma.order.update({ where: { id: orderId }, data: { items: { create: item } } })
    const order = await prisma.order.findUnique({ where: { id: orderId } })
    show(order.total)
  }
}

export async function movesTheCursor(chunks, filter) {
  for (const chunk of chunks) {
    filter.after = chunk.id
    chunk.rows = await prisma.row.findMany(filter)
  }
}

export async function keepsTheAnswer(rows) {
  let rate
  for (const row of rows) {
    if (!rate) rate = await fetch("https://rates.example.com/today")
    row.rate = rate
  }
}

export async function asksForNow(rows) {
  for (const row of rows) row.seen = await prisma.visit.count({ where: { at: { lt: Date.now() } } })
}

const kept = cache(async (orgId) => prisma.settings.findFirst({ where: { orgId } }))

async function getKept(orgId) {
  return cached(orgId, () => prisma.settings.findFirst({ where: { orgId } }))
}

export async function asksWhatIsKept(rows, orgId) {
  for (const row of rows) row.limits = await getKept(orgId)
}

async function takeNumber() {
  await prisma.counter.update({ where: { id: 1 }, data: { value: { increment: 1 } } })
  return prisma.counter.findUnique({ where: { id: 1 } })
}

export async function getsTheNextNumber(rows) {
  for (const row of rows) row.number = await takeNumber()
}
