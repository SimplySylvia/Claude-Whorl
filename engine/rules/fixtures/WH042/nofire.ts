// The same with a store that keeps all keys, an app without a queue, and an app that has a second store for its queue.
// file: send/package.json
{ "name": "send", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "^5.0.0" } }
// file: send/Dockerfile
FROM node:22
// file: send/main.ts
import { Worker } from 'bullmq'

new Worker('send', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: send/infra/main.tf
resource "aws_elasticache_parameter_group" "queue" {
  name   = "queue"
  family = "redis7"
  parameter {
    name  = "maxmemory-policy"
    value = "noeviction"
  }
}

resource "aws_elasticache_replication_group" "tasks" {
  replication_group_id = "send-tasks"
  description          = "Tasks"
  parameter_group_name = aws_elasticache_parameter_group.queue.name
}

resource "aws_lambda_function" "send" {
  function_name = "send"
  image_uri     = "acme/send:1"
  environment {
    variables = { REDIS_HOST = aws_elasticache_replication_group.tasks.primary_endpoint_address }
  }
}
// file: feed/package.json
{ "name": "feed", "scripts": { "start": "node main.js" }, "dependencies": { "ioredis": "^5.0.0" } }
// file: feed/Dockerfile
FROM node:22
// file: feed/main.ts
import Redis from 'ioredis'

const redis = new Redis(process.env.REDIS_HOST)
redis.get('feed').then(console.log)
// file: feed/infra/main.tf
resource "google_redis_instance" "pages" {
  name           = "feed-pages"
  memory_size_gb = 1
}

resource "google_cloud_run_v2_service" "feed" {
  name = "feed"
  template {
    containers {
      image = "acme/feed:1"
      env {
        name  = "REDIS_HOST"
        value = google_redis_instance.pages.host
      }
    }
  }
}
// file: ship/package.json
{ "name": "ship", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "^5.0.0" } }
// file: ship/Dockerfile
FROM node:22
// file: ship/main.ts
import { Queue } from 'bullmq'

export const parcels = new Queue('parcels', { connection: { host: process.env.QUEUE_HOST } })
// file: ship/infra/main.tf
resource "google_redis_instance" "views" {
  name           = "ship-views"
  memory_size_gb = 1
}

resource "google_redis_instance" "parcels" {
  name           = "ship-parcels"
  memory_size_gb = 1
  redis_configs = {
    maxmemory-policy = "noeviction"
  }
}

resource "google_cloud_run_v2_service" "ship" {
  name = "ship"
  template {
    containers {
      image = "acme/ship:1"
      env {
        name  = "CACHE_HOST"
        value = google_redis_instance.views.host
      }
      env {
        name  = "QUEUE_HOST"
        value = google_redis_instance.parcels.host
      }
    }
  }
}
