// Jobs that can't overwrite what a request has set.
import { Queue, Worker } from 'bullmq'
import express from 'express'

const app = express()

// The job's own query leaves a stopped one alone.
app.post('/scans/:id/stop', async (req, res) => {
  await prisma.scan.update({ where: { id: req.params.id }, data: { status: 'STOPPED' } })
  res.end()
})

new Worker('scans', async (job) => {
  await scan(job.data.id)
  await prisma.scan.updateMany({ where: { id: job.data.id, status: 'RUNNING' }, data: { status: 'DONE' } })
})

// A request only sets the status that a job starts from.
app.post('/imports/:id/retry', async (req, res) => {
  await prisma.import.update({ where: { id: req.params.id }, data: { status: 'WAITING' } })
  res.end()
})

new Worker('imports', async (job) => {
  await prisma.import.update({ where: { id: job.data.id }, data: { status: 'WAITING' } })
  await load(job.data.id)
  await prisma.import.update({ where: { id: job.data.id }, data: { status: 'LOADED' } })
})

// Both are requests.
app.post('/tasks/:id/close', async (req, res) => {
  await prisma.task.update({ where: { id: req.params.id }, data: { status: 'CLOSED' } })
  res.end()
})

app.post('/tasks/:id/open', async (req, res) => {
  await prisma.task.update({ where: { id: req.params.id }, data: { status: 'OPEN' } })
  res.end()
})

// The job looks at the row's version, or holds the row in a transaction.
app.post('/syncs/:id/stop', async (req, res) => {
  await prisma.sync.update({ where: { id: req.params.id }, data: { status: 'STOPPED' } })
  res.end()
})

new Worker('syncs', async (job) => {
  const { id, version } = await copy(job.data)
  await prisma.sync.updateMany({ where: { id, version }, data: { status: 'DONE' } })
  await prisma.$transaction(async (tx) => {
    await tx.$queryRaw`SELECT id FROM syncs WHERE id = ${id} FOR UPDATE`
    await tx.sync.update({ where: { id }, data: { status: 'CHECKED' } })
  })
})
