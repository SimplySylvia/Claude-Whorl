// Statuses with a type of their own, and texts that really can be anything.
interface Job {
  status: 'queued' | 'running' | 'finished'
  name: string
  type: string
  stage: string
  level: string
  kind: string
}

export function label(job: Job) {
  if (job.status === 'queued') return 'Waiting'
  if (job.status === 'running') return 'Busy'
  return job.status === 'finished' ? 'Done' : ''
}

export function named(job: Job) {
  return job.name === 'first' || job.name === 'second'
}

export function namedToo(job: Job) {
  return job.name === 'third'
}

export function isText(job: Job) {
  return job.type === 'text/csv' || job.type === 'text/plain'
}

export function isPicture(job: Job) {
  return job.type === 'image/png'
}

export function fromOutside(job: Job, answer) {
  job.stage = answer.stage
  return job.stage === 'build' || job.stage === 'test'
}

export function fromOutsideToo(job: Job) {
  return job.stage === 'deploy'
}

export function onePlace(job: Job) {
  return job.level === 'low' || job.level === 'middle' || job.level === 'high'
}

export function twoNames(job: Job) {
  return job.kind === 'small'
}

export function twoNamesToo(job: Job) {
  return job.kind === 'large'
}

export function noType(row) {
  return row.status === 'a' || row.status === 'b' || row.status === 'c'
}
