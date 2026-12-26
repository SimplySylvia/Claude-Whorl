// A worker on Cloud Run that keeps its CPU, a service that only answers, and a worker that also runs on ECS.
// file: send/package.json
{ "name": "send", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "*" } }
// file: send/Dockerfile
FROM node:22
// file: send/main.ts
import { Worker } from 'bullmq'

new Worker('mail', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: send/infra/main.tf
resource "google_cloud_run_v2_service" "send" {
  name = "send"
  template {
    containers {
      image = "acme/send:1"
      resources {
        limits   = { cpu = "1" }
        cpu_idle = false
      }
    }
  }
}
// file: shop/package.json
{ "name": "shop", "scripts": { "start": "node main.js" }, "dependencies": { "express": "*" } }
// file: shop/Dockerfile
FROM node:22
// file: shop/main.ts
import express from 'express'

express().get('/', (req, res) => res.send('open')).listen(8080)
// file: shop/infra/main.tf
resource "google_cloud_run_v2_service" "shop" {
  name = "shop"
  template {
    containers {
      image = "acme/shop:1"
    }
  }
}
// file: ship/package.json
{ "name": "ship", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "*" } }
// file: ship/Dockerfile
FROM node:22
// file: ship/main.ts
import { Worker } from 'bullmq'

new Worker('mail', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: ship/infra/main.tf
resource "aws_lambda_function" "ship" {
  function_name = "ship"
  image_uri     = "acme/ship:1"
}

resource "aws_ecs_task_definition" "ship" {
  family                = "ship"
  container_definitions = jsonencode([{ name = "ship", image = "acme/ship:1" }])
}

resource "aws_ecs_service" "ship" {
  name            = "ship"
  task_definition = aws_ecs_task_definition.ship.arn
}
