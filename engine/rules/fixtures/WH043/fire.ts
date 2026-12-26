// A worker on Cloud Run as it comes, one on Cloud Run where a file says it, and a timer on Lambda.
// file: mail/package.json
{ "name": "mail", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "*" } }
// file: mail/Dockerfile
FROM node:22
// file: mail/main.ts
import { Worker } from 'bullmq'

new Worker('mail', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: mail/infra/main.tf
resource "google_cloud_run_v2_service" "mail" { // WH043
  name = "mail"
  template {
    containers {
      image = "acme/mail:1"
    }
  }
}
// file: pay/package.json
{ "name": "pay", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "*" } }
// file: pay/Dockerfile
FROM node:22
// file: pay/main.ts
import { Worker } from 'bullmq'

new Worker('mail', async (job) => console.log(job.id), { connection: { host: process.env.REDIS_HOST } })
// file: pay/infra/main.tf
resource "google_cloud_run_v2_service" "pay" {
  name = "pay"
  template {
    containers {
      image = "acme/pay:1"
      resources {
        limits   = { cpu = "1" }
        cpu_idle = true // WH043
      }
    }
  }
}
// file: news/package.json
{ "name": "news", "scripts": { "start": "node main.js" }, "dependencies": { "node-cron": "*" } }
// file: news/Dockerfile
FROM node:22
// file: news/main.ts
import cron from 'node-cron'

cron.schedule('0 6 * * *', () => console.log('a new day'))
// file: news/infra/main.tf
resource "aws_lambda_function" "news" { // WH043
  function_name = "news"
  image_uri     = "acme/news:1"
}
