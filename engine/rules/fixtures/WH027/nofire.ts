// Changes of a status that something looks at first, or that nobody asks for from outside.
import express from 'express'

const app = express()

app.post('/orders/:id/cancel', async (req, res) => {
  const order = await prisma.order.findUnique({ where: { id: req.params.id } })
  if (order.status === 'shipped') return res.status(409).end()
  await prisma.order.update({ where: { id: order.id }, data: { status: 'cancelled' } })
})

// The condition of the change asks.
app.post('/orders/:id/ship', async (req, res) => {
  await prisma.order.updateMany({ where: { id: req.params.id, status: 'paid' }, data: { status: 'shipped' } })
})

// The caller looks.
app.post('/orders/:id/refund', async (req, res) => {
  const { status } = await prisma.order.findUnique({ where: { id: req.params.id } })
  if (status === 'paid') await refund(req.params.id)
})

async function refund(id) {
  await prisma.order.update({ where: { id }, data: { status: 'refunded' } })
}

// Something that it calls looks.
app.post('/orders/:id/hold', async (req, res) => {
  await mustBeOpen(req.params.id)
  await prisma.order.update({ where: { id: req.params.id }, data: { status: 'held' } })
})

async function mustBeOpen(id) {
  const order = await prisma.order.findUnique({ where: { id } })
  if (order.status !== 'open') throw new Error('Not open')
}

// The person chooses the status.
app.put('/orders/:id', async (req, res) => {
  await prisma.order.update({ where: { id: req.params.id }, data: { status: req.body.status } })
})

// The condition comes from somewhere else.
app.post('/orders/close', async (req, res) => {
  await prisma.order.updateMany({ where: { ...open(req.query) }, data: { status: 'closed' } })
})

// Only one status is ever set.
app.post('/news/:id/publish', async (req, res) => {
  await prisma.news.update({ where: { id: req.params.id }, data: { status: 'published' } })
})

// No request leads here: a job writes down how its own work ended.
export async function finish(job) {
  try {
    await work(job)
    await prisma.job.update({ where: { id: job.id }, data: { status: 'done' } })
  } catch {
    await prisma.job.update({ where: { id: job.id }, data: { status: 'failed' } })
  }
}
