// Each branch gives a value for some of a type's names, and the code after it has none for the rest.
type OrderStatus = 'open' | 'paid' | 'shipped' | 'refunded'

enum Channel {
  Email,
  Text = 'text',
  Push = 'push',
  Chat = 'chat',
}

const PLANS = ['free', 'team', 'company', 'trial'] as const
type Plan = (typeof PLANS)[number]

const ZSize = z.enum(['small', 'medium', 'large', 'huge'])
type Size = z.infer<typeof ZSize>

type Upload = { kind: 'waiting' } | { kind: 'running'; done: number } | { kind: 'failed' } | { kind: 'finished' }

export function label(status: OrderStatus) {
  switch (status) { // WH036
    case 'open':
      return 'Waiting for payment'
    case 'paid':
      return 'Paid'
    case 'shipped':
      return 'On its way'
  }
}

export function address(user, channel: Channel) {
  if (channel === Channel.Email) { // WH036
    return user.email
  } else if (channel === Channel.Text || channel === Channel.Push) {
    return user.phone
  }
}

export function seats(plan: Plan) {
  let most
  switch (plan) { // WH036
    case 'free':
      most = 1
      break
    case 'team':
      most = 10
      break
    case 'company': {
      most = 500
      break
    }
  }
  return most
}

export const width = (size: Size) => {
  switch (size) { // WH036
    case 'small':
      return 200
    case 'medium':
      return 400
    case 'large':
      return 800
  }
}

export function line(upload: Upload) {
  if (upload) {
    switch (upload.kind) { // WH036
      case 'waiting':
        return 'Waiting'
      case 'running':
        return upload.done + '%'
      case 'finished':
        return 'Done'
    }
  }
}
