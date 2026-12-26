// Caches that many requests can miss at once without harm.
import express from 'express'
import cron from 'node-cron'

const app = express()

// Only one request asks, and the others wait for it.
app.get('/rates', async (req, res) => {
  const known = await redis.get('rates')
  if (known) return res.json(JSON.parse(known))
  const rates = await withLock('rates', () => prisma.rate.findMany())
  await redis.set('rates', JSON.stringify(rates), 'EX', 60)
  res.json(rates)
})

// Nothing slow is between.
app.get('/words', async (req, res) => {
  const known = await redis.get('words')
  if (known) return res.json(known)
  const words = splitWords(req.query.text)
  await redis.set('words', words)
  res.json(words)
})

function splitWords(text) {
  return text.split(' ')
}

// It looks for one thing and keeps another.
app.get('/visits', async (req, res) => {
  const last = await redis.get('last-visit')
  const visits = await prisma.visit.count()
  await redis.set('visits', visits)
  res.json({ last, visits })
})

// Only a timer asks for this address.
app.post('/cron/totals', async (req, res) => {
  if (await redis.get('totals')) return res.end()
  const totals = await prisma.total.findMany()
  await redis.set('totals', totals)
  res.end()
})

// Only a timer does this, one at a time.
cron.schedule('* * * * *', async () => {
  if (await redis.get('report')) return
  const report = await prisma.report.findFirst()
  await redis.set('report', report)
})
