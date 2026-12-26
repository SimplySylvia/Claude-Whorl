// The same with a platform that waits longer, and a long wait that no request waits for.
// file: send/package.json
{ "name": "send", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "ky": "*" } }
// file: send/Dockerfile
FROM node:22
// file: send/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch('https://rates.example.com', { signal: AbortSignal.timeout(10_000) })
  res.json(answer)
})
// file: send/infra/main.tf
resource "aws_lambda_function" "send" {
  function_name = "send"
  image_uri     = "acme/send:1"
  timeout       = 30
}
// file: shop/package.json
{ "name": "shop", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "axios": "*" } }
// file: shop/Dockerfile
FROM node:22
// file: shop/main.ts
import express from 'express'
import axios from 'axios'

const app = express()

app.get('/', async (req, res) => {
  const answer = await axios.get('https://rates.example.com', { timeout: 30_000 })
  res.json(answer)
})
// file: shop/infra/main.tf
resource "aws_lb" "shop" {
  name = "shop"
}

resource "aws_lb_target_group" "shop" {
  port = 3000
}

resource "aws_lb_listener" "shop" {
  load_balancer_arn = aws_lb.shop.arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.shop.arn
  }
}

resource "aws_ecs_task_definition" "shop" {
  family                = "shop"
  container_definitions = jsonencode([{ name = "shop", image = "acme/shop:1" }])
}

resource "aws_ecs_service" "shop" {
  name            = "shop"
  task_definition = aws_ecs_task_definition.shop.arn
  load_balancer {
    target_group_arn = aws_lb_target_group.shop.arn
    container_name   = "shop"
    container_port   = 3000
  }
}
// file: ship/package.json
{ "name": "ship", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "ky": "*" } }
// file: ship/Dockerfile
FROM node:22
// file: ship/main.ts
import express from 'express'

const app = express()

app.get('/', async (req, res) => {
  const answer = await fetch('https://rates.example.com', { signal: AbortSignal.timeout(90000) })
  res.json(answer)
})
// file: ship/infra/main.tf
resource "google_cloud_run_v2_service" "ship" {
  name = "ship"
  template {
    containers {
      image = "acme/ship:1"
    }
  }
}
// file: news/package.json
{ "name": "news", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*", "ky": "*" } }
// file: news/Dockerfile
FROM node:22
// file: news/main.ts
import express from 'express'

const app = express()

async function load() {
  await fetch('https://rates.example.com', { signal: AbortSignal.timeout(90_000) })
}

app.get('/', (req, res) => {
  load()
  res.json('soon')
})
// file: news/infra/main.tf
resource "aws_lb" "news" {
  name = "news"
}

resource "aws_lb_target_group" "news" {
  port = 3000
}

resource "aws_lb_listener" "news" {
  load_balancer_arn = aws_lb.news.arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.news.arn
  }
}

resource "aws_ecs_task_definition" "news" {
  family                = "news"
  container_definitions = jsonencode([{ name = "news", image = "acme/news:1" }])
}

resource "aws_ecs_service" "news" {
  name            = "news"
  task_definition = aws_ecs_task_definition.news.arn
  load_balancer {
    target_group_arn = aws_lb_target_group.news.arn
    container_name   = "news"
    container_port   = 3000
  }
}
