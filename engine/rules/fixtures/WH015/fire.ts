export async function asksForEachTeam(users) {
  for (const user of users) {
    const team = await prisma.team.findUnique({ where: { id: user.teamId } }) // WH015
    user.team = team.name
  }
}

export async function asksForEachRow(rows) {
  for (let i = 0; i < rows.length; i++) {
    const id = rows[i].ownerId
    const [owner] = await db.select().from(users).where(eq(users.id, id)) // WH015
    if (owner) rows[i].owner = owner.name
  }
}

export async function requestsEach(repos) {
  const stars = {}
  for (const repo of repos) {
    const answer = await fetch(`https://api.example.com/repos/${repo}`) // WH015
    stars[repo] = answer.stars
  }
  return stars
}

class Orders {
  async getOwner(id) {
    return this.findOwner(id)
  }

  async findOwner(id) {
    return this.userRepository.findOne({ id })
  }

  async addOwners(orders) {
    for (const order of orders) {
      order.owner = await this.getOwner(order.userId) // WH015
    }
  }
}
