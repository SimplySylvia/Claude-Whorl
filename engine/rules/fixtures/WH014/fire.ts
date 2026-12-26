// Two apps that ask each other for something.
// file: orders/package.json
{ "name": "orders", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: orders/main.ts
import express from 'express'

const app = express()

app.get('/orders/open', async (req, res) => {
  const answer = await fetch(`${process.env.OTHER_URL}/stock/levels`) // WH014
  res.json(await answer.json())
})
// file: stock/package.json
{ "name": "stock", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: stock/main.ts
import express from 'express'

const app = express()

app.get('/stock/levels', async (req, res) => {
  const answer = await fetch(`${process.env.OTHER_URL}/orders/open`)
  res.json(await answer.json())
})
