import { db } from "./db"

/** The three regions with the most shops, with the team that looks after each. */
export async function topRegions() {
  const regions = await db.region.findMany({ orderBy: { shops: "desc" }, take: 3 })
  const rows = []
  for (const region of regions) {
    const team = await db.team.findUnique({ where: { id: region.teamId } })
    rows.push({ region: region.name, team: team?.name })
  }
  return rows
}
