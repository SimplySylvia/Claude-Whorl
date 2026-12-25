// Statuses that can be any text by their type, though the code knows every name.
interface Job {
  id: string
  status: string
}

type PanelProps = {
  mode: string | null
}

export function label(job: Job) {
  if (job.status === 'queued') return 'Waiting' // WH037
  if (job.status === 'running') return 'Busy'
  return 'Done'
}

export function stop(job: Job) {
  if (job.status !== 'finished') {
    job.status = 'stopped'
  }
}

export function Panel({ mode }: PanelProps) {
  switch (mode) {
    case 'list': // WH037
      return list()
    case 'grid':
      return grid()
  }
}

export function title(props: PanelProps) {
  return props.mode === 'calendar' ? 'Calendar' : 'Items'
}
