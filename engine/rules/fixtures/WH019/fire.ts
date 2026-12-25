// Work that always leads to the same work again.
import { task } from '@trigger.dev/sdk'
import { Queue, Worker } from 'bullmq'

const mails = new Queue('mails')
const reports = new Queue('reports')
const charts = new Queue('charts')
const orders = new Queue('orders')

new Worker('mails', async (job) => {
  await deliver(job.data)
  await mails.add('welcome', job.data) // WH019
})

new Worker('reports', async (job) => {
  await write(job.data)
  await charts.add('draw', { report: job.data.report }) // WH019
})

new Worker('charts', async (job) => {
  await finish(job)
})

async function finish(job) {
  if (job.name === 'draw') {
    await reports.add('write', { report: job.data.report })
  }
}

new Worker('orders', async (job) => {
  try {
    await pay(job.data)
  } catch (error) {
    await orders.add('pay', job.data) // WH019
  }
})

export const sync = task({
  id: 'sync',
  run: async (payload) => {
    await copy(payload)
    await sync.trigger(payload) // WH019
  },
})
