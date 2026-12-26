// Answers from a cache that all requests work out again when it is empty.
import express from 'express'

const app = express()

app.get('/prices', async (req, res) => {
  const known = await redis.get('prices')
  if (known) return res.json(JSON.parse(known))
  const prices = await prisma.price.findMany() // WH024
  await redis.set('prices', JSON.stringify(prices), 'EX', 60)
  res.json(prices)
})

app.get('/stats/:shop', async (req, res) => res.json(await statsOf(req.params.shop)))

async function statsOf(shop) {
  const key = `stats:${shop}`
  let stats = await this.cache.get(key)
  if (!stats) {
    stats = await countSales(shop) // WH024
    await this.cache.set(key, stats, 60_000)
  }
  return stats
}

async function countSales(shop) {
  return prisma.sale.groupBy({ by: ['day'], where: { shop } })
}
