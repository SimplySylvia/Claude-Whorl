// Texts that a value can't be by its type, and a status that is spelled in two ways where the type is only a text.
type OrderStatus = 'open' | 'paid' | 'cancelled'

interface Order {
  id: string
  status: OrderStatus
  speed: 'slow' | 'fast' | null
}

const ROLES = ['owner', 'editor', 'viewer'] as const
type Role = (typeof ROLES)[number]

interface Task {
  state: string
}

export function ship(order: Order) {
  if (order.status === 'canceled') { // WH034
    return
  }
  send(order.id)
}

export function close(order: Order) {
  order.status = 'done' as any // WH034
}

export function price({ status, speed }: Order) {
  if (status !== 'payed') return 0 // WH034
  return speed === 'quick' ? 10 : 5 // WH034
}

export function mayEdit(role: Role) {
  switch (role) {
    case 'owner':
    case 'admin': // WH034
      return true
    default:
      return false
  }
}

export function start(task: Task) {
  task.state = 'in_progress'
}

export function isBusy(task: Task) {
  return task.state === 'in_progress'
}

export function badge(task: Task) {
  return task.state === 'in-progress' ? 'Busy' : 'Free' // WH034
}
