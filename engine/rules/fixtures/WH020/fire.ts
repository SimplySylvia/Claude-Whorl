// A queue, a loop and a package that each try again.
import { Queue, Worker } from 'bullmq'
import { backOff } from 'exponential-backoff'

const mails = new Queue('mails', { defaultJobOptions: { attempts: 5 } })

export const later = (mail) => mails.add('send', mail)

new Worker('mails', async (job) => {
  await send(job.data)
})

async function send(mail) {
  for (let attempt = 1; attempt <= 3; attempt++) { // WH020
    try {
      return await fetch('https://mail.example.com', { method: 'POST', body: mail })
    } catch (error) {
      if (attempt === 3) throw error
      await sleep(attempt * 1000)
    }
  }
}

async function withRetry(run, tries = 4) {
  let last
  for (let attempt = 0; attempt < tries; attempt++) {
    try {
      return await run()
    } catch (error) {
      last = error
      await sleep(1000)
    }
  }
  throw last
}

const ask = (id) => backOff(() => fetch(`https://api.example.com/${id}`), { numOfAttempts: 3 }) // WH020

export const load = (id) => withRetry(async () => {
  const answer = await ask(id)
  return answer.json()
})
