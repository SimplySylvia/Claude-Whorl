// A task on AWS that isn't told where to ask, and a Cloud Run service that is told so under another name.
// file: bill/package.json
{ "name": "bill", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: bill/Dockerfile
FROM node:22
// file: bill/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch(`https://${process.env.RATES_HOST}/today`)
  res.json({ answer, from: process.env.SENDER })
})
app.listen(process.env.PORT)
// file: bill/infra/main.tf
resource "aws_ecs_task_definition" "bill" {
  family                = "bill"
  container_definitions = jsonencode([{ // WH045
    name        = "bill"
    image       = "acme/bill:1"
    environment = [{ name = "SENDER", value = "hello@example.com" }]
  }])
}

resource "aws_ecs_service" "bill" {
  name            = "bill"
  task_definition = aws_ecs_task_definition.bill.arn
}
// file: loan/package.json
{ "name": "loan", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: loan/Dockerfile
FROM node:22
// file: loan/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const url = process.env.DATABASE_URL
  res.json(await connect(url, process.env.CURRENCY))
})
app.listen(process.env.PORT)
// file: loan/infra/main.tf
resource "google_cloud_run_v2_service" "loan" {
  name = "loan"
  template {
    containers { // WH045
      image = "acme/loan:1"
      env {
        name  = "CURRENCY"
        value = "1"
      }
      env {
        name  = "DATABASE_URI"
        value = "1"
      }
    }
  }
}
