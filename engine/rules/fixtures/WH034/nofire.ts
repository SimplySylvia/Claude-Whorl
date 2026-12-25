// Texts that the type has, values with no known type, and spellings that a function knows on purpose.
import type { Remote } from 'elsewhere'

type OrderStatus = 'open' | 'paid' | 'cancelled'
type Known = OrderStatus | 'lost'
type Loose = Exclude<OrderStatus, 'open'>

interface Order {
  status: OrderStatus
  error: string
}

interface Task {
  state: string
}

export function known(order: Order, status: Known) {
  if (order.status === 'cancelled' || status === 'lost') return
  order.status = 'paid'
}

export function noType(order, remote: Remote) {
  return order.status === 'canceled' || remote.status === 'canceled'
}

export function notRead(status: Loose) {
  return status === 'canceled'
}

export function otherVariable(status: OrderStatus, rows) {
  return rows.filter((status) => status === 'canceled')
}

export function both(task: Task) {
  return task.state === 'teamlead' || task.state === 'team lead'
}

export function lead(task: Task) {
  task.state = 'teamlead'
}

export function different(task: Task) {
  return task.state === 'active' || task.state === 'inactive'
}

export function first(order: Order) {
  order.error = 'A name is required'
}

export function second(order: Order) {
  order.error = 'A name is required.'
}
