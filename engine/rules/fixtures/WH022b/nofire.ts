import { prisma } from "./store"

export async function needsIt(id) {
  const user = await prisma.user.findFirst({ where: { id } })
  const team = await prisma.team.findFirst({ where: { id: user.teamId } })
  return team
}

export async function checksFirst(id) {
  const user = await prisma.user.findFirst({ where: { id } })
  if (!user) return null
  const teams = await prisma.team.findMany({ where: { owner: id } })
  return teams
}

export async function together(id) {
  const [user, teams] = await Promise.all([
    prisma.user.findFirst({ where: { id } }),
    prisma.team.findMany({ where: { owner: id } }),
  ])
  return { user, teams }
}

export async function oneLine(tx, id) {
  const user = await tx.user.findFirst({ where: { id } })
  const teams = await tx.team.findMany({ where: { owner: id } })
  return { user, teams }
}
