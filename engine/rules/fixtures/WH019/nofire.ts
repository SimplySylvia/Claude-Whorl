// Work that hands on work, and ends, waits, or is something else.
import { Queue, Worker } from 'bullmq'

const pages = new Queue('pages')
const teams = new Queue('teams')
const retries = new Queue('retries')
const clocks = new Queue('clocks')
const slow = new Queue('slow')
const trees = new Queue('trees')
const once = new Queue('once')
const steps = new Queue('steps')

new Worker('pages', async (job) => {
  const { next } = await load(job.data.page)
  if (next) await pages.add('page', { page: next })
})

new Worker('teams', async (job) => {
  switch (job.name) {
    case 'all':
      await teams.add('one', { team: 1 })
      break
    case 'one':
      await report(job.data.team)
  }
})

new Worker('retries', async (job) => {
  try {
    await pay(job.data)
  } catch (error) {
    if (job.data.attempt > 3) throw error
    await retries.add('pay', { ...job.data, attempt: job.data.attempt + 1 })
  }
})

new Worker('clocks', async (job) => {
  await look(job.data)
  await clocks.add('look', job.data, { delay: 60_000 })
})

new Worker('slow', async (job) => {
  await look(job.data)
  await sleep(60_000)
  await slow.add('look', job.data)
})

new Worker('trees', async (job) => {
  const children = await list(job.data.folder)
  for (const folder of children) await trees.add('folder', { folder })
  await Promise.all(children.map((folder) => trees.add('folder', { folder })))
})

new Worker('once', async (job) => {
  await once.add('sum', job.data, { jobId: job.data.day })
})

new Worker('steps', async (job) => {
  if (job.name === 'first') {
    return steps.add('second', job.data)
  }
  if (job.name !== 'second') return
  await steps.add('third', job.data)
})
