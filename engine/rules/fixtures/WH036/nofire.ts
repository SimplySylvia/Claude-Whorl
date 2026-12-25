// Branches that have every name, say what the rest gets, or are about a few names on purpose.
type OrderStatus = 'open' | 'paid' | 'shipped' | 'refunded'
type Level = 'low' | 'middle' | 'high' | 'unknown'

export function all(status: OrderStatus) {
  switch (status) {
    case 'open':
      return 'Waiting for payment'
    case 'paid':
      return 'Paid'
    case 'shipped':
      return 'On its way'
    case 'refunded':
      return 'Refunded'
  }
}

export function rest(status: OrderStatus) {
  switch (status) {
    case 'open':
      return 1
    case 'paid':
      return 2
    case 'shipped':
      return 3
    default:
      return 0
  }
}

export function after(status: OrderStatus) {
  switch (status) {
    case 'open':
      return 1
    case 'paid':
      return 2
    case 'shipped':
      return 3
  }
  return 0
}

export function outside(status: OrderStatus, known: boolean) {
  if (known) {
    if (status === 'open') {
      return 1
    } else if (status === 'paid') {
      return 2
    } else if (status === 'shipped') {
      return 3
    }
  }
  return undefined
}

export function before(status: OrderStatus) {
  let days = 0
  switch (status) {
    case 'open':
      days = 1
      break
    case 'paid':
      days = 2
      break
    case 'shipped':
      days = 3
      break
  }
  return days
}

export function mentioned(status: OrderStatus) {
  if (status === 'refunded') log('refunded')
  switch (status) {
    case 'open':
      return 1
    case 'paid':
      return 2
    case 'shipped':
      return 3
  }
}

export function few(status: OrderStatus) {
  if (status === 'open') {
    return 'Waiting for payment'
  } else if (status === 'paid') {
    return 'Paid'
  }
}

export function noStatus(level: Level) {
  switch (level) {
    case 'low':
      return 1
    case 'middle':
      return 2
    case 'high':
      return 3
  }
}

export function onlyActs(status: OrderStatus): void {
  switch (status) {
    case 'open':
      return remind()
    case 'paid':
      return pack()
    case 'shipped':
      return track()
  }
}

export function eachOne(statuses: OrderStatus[]) {
  for (const status of statuses) {
    switch (status) {
      case 'open':
        return 1
      case 'paid':
        return 2
      case 'shipped':
        return 3
    }
  }
}

export function promised(order): number {
  switch (order.step) {
    case 'open':
      return 1
    case 'paid':
      return 2
    case 'shipped':
      return 3
  }
}

export function otherNames(shape) {
  switch (shape) {
    case 'circle':
      return 1
    case 'square':
      return 2
    case 'line':
      return 3
  }
}
