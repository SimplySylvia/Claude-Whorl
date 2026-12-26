// One app asks the other. That one only asks somebody outside, and itself.
// file: billing/package.json
{ "name": "billing", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: billing/main.ts
import express from 'express'

const app = express()

app.get('/invoices/due', async (req, res) => {
  const answer = await fetch(`${process.env.OTHER_URL}/letters/sent`)
  res.json(await answer.json())
})
// file: mail/package.json
{ "name": "mail", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: mail/main.ts
import express from 'express'

const app = express()

app.get('/letters/sent', async (req, res) => {
  const answer = await fetch('https://api.example.com/letters')
  const mine = await fetch(`${process.env.OWN_URL}/letters/kept`)
  res.json([await answer.json(), await mine.json()])
})
app.get('/letters/kept', (req, res) => res.json([]))
