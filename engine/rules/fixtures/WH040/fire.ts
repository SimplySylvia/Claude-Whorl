// Jobs that finish work which a request has stopped in the meantime.
import { Queue, Worker } from 'bullmq'
import cron from 'node-cron'
import express from 'express'

const app = express()
const exportsQueue = new Queue('ledger-exports')

app.post('/ledger-exports', async (req, res) => {
  const made = await prisma.ledgerExport.create({ data: { status: 'QUEUED' } })
  await exportsQueue.add('run', { id: made.id })
  res.json(made)
})

app.post('/ledger-exports/:id/cancel', async (req, res) => {
  await prisma.ledgerExport.update({ where: { id: req.params.id, status: 'QUEUED' }, data: { status: 'CANCELLED' } })
  res.end()
})

new Worker('ledger-exports', async (job) => {
  const file = await writeFile(job.data.id)
  await finishLedgerExport(job.data.id, file)
})

async function finishLedgerExport(id, file) {
  await prisma.ledgerExport.update({ where: { id }, data: { status: 'DONE', file } }) // WH040
}

app.post('/campaigns/:id/stop', async (req, res) => {
  await pool.query("UPDATE campaigns SET state = 'stopped' WHERE id = $1", [req.params.id])
  res.end()
})

cron.schedule('0 * * * *', async () => {
  for (const { id } of await dueCampaigns()) {
    await sendCampaign(id)
    await pool.query("UPDATE campaigns SET state = 'sent' WHERE id = $1", [id]) // WH040
  }
})
