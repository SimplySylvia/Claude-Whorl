import { prisma } from "./store"

export async function page(id) {
  const user = await prisma.user.findFirst({ where: { id } })
  const teams = await prisma.team.findMany({ where: { owner: id } }) // WH022b
  return { user, teams }
}
