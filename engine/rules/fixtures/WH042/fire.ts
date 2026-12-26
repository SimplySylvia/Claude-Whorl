// A queue in ElastiCache as it comes, one in ElastiCache with a setting that is meant for a cache, and one in Memorystore as it comes.
// file: mail/package.json
{ "name": "mail", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "^5.0.0" } }
// file: mail/Dockerfile
FROM node:22
// file: mail/main.ts
import { Worker } from 'bullmq'

new Worker('mail', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: mail/infra/main.tf
resource "aws_elasticache_cluster" "jobs" { // WH042
  cluster_id = "mail-jobs"
  engine     = "redis"
  node_type  = "cache.t4g.small"
}

resource "aws_lambda_function" "mail" {
  function_name = "mail"
  image_uri     = "acme/mail:1"
  environment {
    variables = { REDIS_HOST = aws_elasticache_cluster.jobs.cache_nodes[0].address }
  }
}
// file: pay/package.json
{ "name": "pay", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "^5.0.0" } }
// file: pay/Dockerfile
FROM node:22
// file: pay/main.ts
import { Queue } from 'bullmq'

export const payments = new Queue('payments', { connection: { host: process.env.REDIS_HOST } })
// file: pay/infra/main.tf
resource "aws_elasticache_parameter_group" "small" {
  name   = "small"
  family = "redis7"
  parameter {
    name  = "maxmemory-policy"
    value = "allkeys-lru" // WH042
  }
}

resource "aws_elasticache_replication_group" "jobs" {
  replication_group_id = "pay-jobs"
  description          = "Jobs"
  node_type            = "cache.t4g.small"
  parameter_group_name = aws_elasticache_parameter_group.small.name
}

resource "aws_lambda_function" "pay" {
  function_name = "pay"
  image_uri     = "acme/pay:1"
  environment {
    variables = { REDIS_HOST = aws_elasticache_replication_group.jobs.primary_endpoint_address }
  }
}
// file: post/package.json
{ "name": "post", "scripts": { "start": "node main.js" }, "dependencies": { "bull": "^4.0.0" } }
// file: post/Dockerfile
FROM node:22
// file: post/main.ts
import Queue from 'bull'

const posts = new Queue('posts', { redis: { host: process.env.REDIS_HOST } })
posts.process(async (job) => console.log(job.id))
// file: post/infra/main.tf
resource "google_redis_instance" "jobs" { // WH042
  name           = "post-jobs"
  memory_size_gb = 1
}

resource "google_cloud_run_v2_service" "post" {
  name = "post"
  template {
    containers {
      image = "acme/post:1"
      env {
        name  = "REDIS_HOST"
        value = google_redis_instance.jobs.host
      }
    }
  }
}
