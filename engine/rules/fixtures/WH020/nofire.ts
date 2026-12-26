// Tries that don't add up to many.
import { Queue, Worker } from 'bullmq'
import { backOff } from 'exponential-backoff'

const files = new Queue('files', { defaultJobOptions: { attempts: 3 } })
const notes = new Queue('notes', { defaultJobOptions: { attempts: 9 } })

export const later = (file) => Promise.all([files.add('store', file), notes.add('tell', file)])

// 3 times 3 is not much
new Worker('files', async (job) => {
  await backOff(() => fetch('https://files.example.com', { method: 'PUT', body: job.data }), { numOfAttempts: 3 })
})

// the error stays here, so the queue has nothing to try again
new Worker('notes', async (job) => {
  try {
    await backOff(() => fetch('https://notes.example.com', { method: 'POST', body: job.data }), { numOfAttempts: 8 })
  } catch (error) {
    console.error('no note', error)
  }
})

// each only tries again after an error of its own
export async function book(seat) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      return await store(seat)
    } catch (error) {
      if (!isTaken(error)) throw error
    }
  }
  throw new Error('all taken')
}

async function store(seat) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      return await db.seat.create({ data: seat })
    } catch (error) {
      if (!isDeadlock(error)) throw error
    }
  }
  throw new Error('still locked')
}
