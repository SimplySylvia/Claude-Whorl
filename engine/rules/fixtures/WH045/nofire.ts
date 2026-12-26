// Each setting is given, isn't needed, or may come from a place that no file shows.
// file: ship/package.json
{ "name": "ship", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: ship/Dockerfile
FROM node:22
ENV SENDER=hello@example.com
// file: ship/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch(`https://${process.env.RATES_HOST}/today`)
  res.json({ answer, key: `${process.env.RATES_KEY}`, from: `${process.env.SENDER}` })
})
app.listen(process.env.PORT)
// file: ship/infra/main.tf
resource "aws_ecs_task_definition" "ship" {
  family                = "ship"
  container_definitions = jsonencode([{
    name        = "ship"
    image       = "acme/ship:1"
    environment = [{ name = "RATES_HOST", value = "rates.example.com" }]
    secrets     = [{ name = "RATES_KEY", valueFrom = "arn:aws:ssm:eu-west-1:1:parameter/rates" }]
  }])
}

resource "aws_ecs_service" "ship" {
  name            = "ship"
  task_definition = aws_ecs_task_definition.ship.arn
}
// file: yard/package.json
{ "name": "yard", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: yard/Dockerfile
FROM node:22
// file: yard/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const host = process.env.RATES_HOST || 'rates.example.com'
  const key = process.env.RATES_KEY
  if (key) res.set('x-key', key)
  res.json({ host, trace: process.env.TRACE, currency: process.env.CURRENCY })
})
app.listen(process.env.PORT)
// file: yard/infra/main.tf
resource "google_cloud_run_v2_service" "yard" {
  name = "yard"
  template {
    containers {
      image = "acme/yard:1"
      env {
        name  = "CURRENCY"
        value = "1"
      }
    }
  }
}
// file: dock/package.json
{ "name": "dock", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: dock/Dockerfile
FROM node:22
// file: dock/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  res.json(await fetch(`https://${process.env.RATES_HOST}/today`), process.env.CURRENCY)
})
app.listen(process.env.PORT)
// file: dock/infra/main.tf
resource "aws_ecs_task_definition" "dock" {
  family                = "dock"
  container_definitions = jsonencode([{
    name        = "dock"
    image       = "acme/dock:1"
    environment = [{ name = "CURRENCY", value = "EUR" }]
    environmentFiles = [{ type = "s3", value = "arn:aws:s3:::acme/dock.env" }]
  }])
}

resource "aws_ecs_service" "dock" {
  name            = "dock"
  task_definition = aws_ecs_task_definition.dock.arn
}
// file: fund/package.json
{ "name": "fund", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: fund/Dockerfile
FROM node:22
// file: fund/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  res.json(await fetch(`https://${process.env.RATES_HOST}/today`), process.env.CURRENCY)
})
app.listen(process.env.PORT)
// file: fund/infra/main.tf
resource "google_cloud_run_v2_service" "fund" {
  name = "fund"
  template {
    containers {
      image = "acme/fund:1"
      env {
        name  = "CURRENCY"
        value = "1"
      }
      dynamic "env" {
        for_each = var.settings
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}
