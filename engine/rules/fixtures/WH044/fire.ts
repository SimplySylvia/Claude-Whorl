// A Lambda with its three seconds, a load balancer with its minute, and a Cloud Run service with a time of its own.
// file: mail/package.json
{ "name": "mail", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "ky": "*" } }
// file: mail/Dockerfile
FROM node:22
// file: mail/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch('https://rates.example.com', { signal: AbortSignal.timeout(10_000) })
  res.json(answer)
})
// file: mail/infra/main.tf
resource "aws_lambda_function" "mail" { // WH044
  function_name = "mail"
  image_uri     = "acme/mail:1"
}
// file: pay/package.json
{ "name": "pay", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "axios": "*" } }
// file: pay/Dockerfile
FROM node:22
// file: pay/main.ts
import express from 'express'
import axios from 'axios'

const LONGEST = 2 * 60 * 1000

const app = express()

app.get('/', async (req, res) => {
  const answer = await axios.get('https://rates.example.com', { timeout: LONGEST })
  res.json(answer)
})
// file: pay/infra/main.tf
resource "aws_lb" "pay" { // WH044
  name = "pay"
}

resource "aws_lb_target_group" "pay" {
  port = 3000
}

resource "aws_lb_listener" "pay" {
  load_balancer_arn = aws_lb.pay.arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.pay.arn
  }
}

resource "aws_ecs_task_definition" "pay" {
  family                = "pay"
  container_definitions = jsonencode([{ name = "pay", image = "acme/pay:1" }])
}

resource "aws_ecs_service" "pay" {
  name            = "pay"
  task_definition = aws_ecs_task_definition.pay.arn
  load_balancer {
    target_group_arn = aws_lb_target_group.pay.arn
    container_name   = "pay"
    container_port   = 3000
  }
}
// file: trip/package.json
{ "name": "trip", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "ky": "*" } }
// file: trip/Dockerfile
FROM node:22
// file: trip/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch('https://rates.example.com', { signal: AbortSignal.timeout(90000) })
  res.json(answer)
})
// file: trip/infra/main.tf
resource "google_cloud_run_v2_service" "trip" {
  name = "trip"
  template {
    timeout = "60s" // WH044
    containers {
      image = "acme/trip:1"
    }
  }
}
