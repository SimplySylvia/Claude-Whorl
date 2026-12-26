# What Whorl looks for

Whorl checks your code with fixed rules, with no model involved. This page lists every rule that works today: what it finds, a short example,
and what it leaves alone. [The rules catalog](../PRD.md#rules-catalog) says what may come next.

To see what the rules find in a repo, from a clone of this one:

```bash
engine/whorl check path/to/repo     # list the problems, with file and line
engine/whorl rules path/to/repo     # list the rules and how each is set
```

A finding shows the way to the problem step by step, the lines that cause it, and why it might be wrong. It never says what to write instead.

**Levels** are High, Medium, Low and Info. A finding is one level lower in a test file, and one lower when the rule isn't sure.

| Rule | What it finds | Level |
| --- | --- | --- |
| **Loops that don't end, or do too much** | | |
| [WH001](#wh001) | Loop with no reachable exit | High |
| [WH002](#wh002) | Loop condition never changes | High |
| [WH003](#wh003) | List changed while looping over it | Medium |
| [WH006](#wh006) | Nested loop over the same list | Low |
| [WH008](#wh008) | Recursion with no base case | High |
| [WH019](#wh019) | Queue or event that feeds itself | High |
| **Slow or careless requests** | | |
| [WH005](#wh005) | Slow call repeated in a loop when once would do | Medium |
| [WH015](#wh015) | One query or request per item in a loop | Medium |
| [WH021](#wh021) | Pagination that trusts the answer to end it | Low |
| [WH022a](#wh022a) | Work in a loop that nothing waits for | High |
| [WH022b](#wh022b) | Questions that wait for each other without need | Info, off by default |
| [WH022c](#wh022c) | As many requests at once as a list is long | Medium |
| [WH023](#wh023) | Polling that can overlap or never end | Medium |
| **Trying again after a failure** | | |
| [WH007](#wh007) | Swallowed error in a retry loop | High |
| [WH012a](#wh012a) | Retry with no limit | High |
| [WH012b](#wh012b) | Retry with no wait | Medium |
| [WH016](#wh016) | Retry with no time limit, or the same wait for everybody | Medium |
| [WH020](#wh020) | Retries on top of retries | High |
| **Files that lean on each other** | | |
| [WH010](#wh010) | Files that import each other in a circle | Medium |
| [WH011](#wh011) | A file in the middle of everything | Low |
| [WH014](#wh014) | Apps that ask each other in a circle | Medium |
| **React effects** | | |
| [WH017](#wh017) | Timer or listener with no cleanup | Medium |
| [WH018](#wh018) | Effect that sets what makes it run again | High |
| **Statuses and flags** | | |
| [WH024](#wh024) | Answer that every request works out again at once | Medium, off by default |
| [WH025](#wh025) | Query by a column without an index | Low |
| [WH027](#wh027) | Status changed without a look at the one before | Medium |
| [WH030](#wh030) | True/false flags that act as one status | Medium |
| [WH031](#wh031) | Flags that contradict each other | High |
| [WH034](#wh034) | Status that its type doesn't have | High |
| [WH035](#wh035) | Status that is asked for and never set | Low |
| [WH036](#wh036) | Branch that forgets a status | Medium |
| [WH037](#wh037) | Status that can be any text | Low |
| [WH039](#wh039) | Status that is set without its time | Low |
| [WH040](#wh040) | Job that overwrites what a request has set | High |
| **Where the app runs** | | |
| [WH042](#wh042) | Job queue on a store that removes keys when full | Medium |
| [WH043](#wh043) | Worker that stands still between requests | High |
| [WH044](#wh044) | Platform that gives up before the code does | Medium |
| [WH045](#wh045) | Setting that the code reads and nothing sets | Medium |
| **Code that does nothing** | | |
| [WH004](#wh004) | Code that can never run | Low |
| [WH009](#wh009) | Function that nothing uses | Low |

## Loops that don't end, or do too much

<a id="wh001"></a>

### WH001: Loop with no reachable exit

Nothing in the loop can leave it: no `break`, `return` or error that gets out. It runs until something outside stops the program.

```ts
export async function work(queue) {
  while (true) {
    const job = await queue.pull()
    if (job) await handle(job)
  }
}
```

**Left alone:** generators, where the code that reads from them decides when to stop, and loops that end the program.

<a id="wh002"></a>

### WH002: Loop condition never changes

The condition reads something that stays the same while the loop runs. The loop never starts, or never ends.

```ts
export function savesAll(limit: number) {
  let i = 0
  while (i < limit) {
    save(i)
  }
}
```

**Left alone:** conditions that a callback, another function or another name for the same thing could change.

<a id="wh003"></a>

### WH003: List changed while looping over it

Taking an item out moves the rest up, so the loop skips the next one or does one twice.

```ts
export function dropOld(rows: Row[]) {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i].old) rows.splice(i, 1)
  }
}
```

**Left alone:** loops that go backwards, step back after taking one out, go over a copy, or stop right after the change.

<a id="wh006"></a>

### WH006: Nested loop over the same list

For each item, the loop goes through the whole list again. Twice the items take four times as long.

```ts
export function findParents(rows) {
  for (const row of rows) {
    row.parent = rows.find((other) => other.id === row.parentId)
  }
}
```

**Left alone:** loops that compare each pair once, and short lists written out in the code.

<a id="wh008"></a>

### WH008: Recursion with no base case

Every way through the function calls it again, so it never comes back. This also works for functions that call each other in a circle.

```ts
export function depth(tree) {
  return 1 + depth(tree.parent)
}
```

**Left alone:** functions with one way through that doesn't call again.

<a id="wh019"></a>

### WH019: Queue or event that feeds itself

A worker does a job and hands the same job on again, each time, so the queue never gets empty. Whorl also finds this when the way back leads
through other functions, or through other queues and their workers. The same goes for a worker that hands on a job each time it fails: when it
can't succeed, it tries for ever and never pauses. This works for Bull, BullMQ, NestJS, Trigger.dev and Inngest.

```ts
import { Queue, Worker } from 'bullmq'

const orders = new Queue('orders')

new Worker('orders', async (job) => {
  try {
    await pay(job.data)
  } catch (error) {
    await orders.add('pay', job.data)
  }
})
```

**Left alone:** work that is only handed on under a condition or for each item of a list, after a wait or with a delay, with a count of the attempts,
or with an id that lets the queue drop what it has already.

## Slow or careless requests

<a id="wh005"></a>

### WH005: Slow call repeated in a loop when once would do

Each turn sends the same query, request or file read, and nothing in the loop can change the answer. Whorl also follows the call through the repo's
own functions.

```ts
export async function addTeam(rows, teamId) {
  for (const row of rows) {
    const team = await prisma.team.findUnique({ where: { id: teamId } })
    row.team = team.name
  }
}
```

**Left alone:** calls that look again after a change, take the next batch, or ask for something kept in memory.

<a id="wh015"></a>

### WH015: One query or request per item in a loop

A list of 200 orders sends 200 queries, one after the other. This is often called an N+1 query.

```ts
export async function addOwners(orders) {
  for (const order of orders) {
    order.owner = await prisma.user.findUnique({ where: { id: order.userId } })
  }
}
```

**Left alone:** batches, searches that stop at the first match, and loops where a turn needs the answer of the last one.

<a id="wh021"></a>

### WH021: Pagination that trusts the answer to end it

The next page comes from the last answer. If a service names the same page twice, the loop goes round for ever.

```ts
export async function everything() {
  const all = []
  let cursor
  do {
    const page = await list({ cursor })
    all.push(...page.items)
    cursor = page.nextCursor
  } while (cursor)
  return all
}
```

**Left alone:** loops that compare the new page with the last one, count pages or look at the clock. It is Low because most services do name a new page.

<a id="wh022a"></a>

### WH022a: Work in a loop that nothing waits for

The function goes on before the work is done, and an error in it is lost. `forEach` with an `async` function does this too.

```ts
export async function removeAll(paths) {
  paths.forEach(async (path) => {
    await files.remove(path)
  })
}
```

**Left alone:** work marked with `void`, with a `.catch(…)`, or in a function that catches its own errors.

<a id="wh022b"></a>

### WH022b: Questions that wait for each other without need

Two questions to a database or server wait in line, though the second doesn't use the first answer. It is off by default, because the order is often
on purpose. `engine/whorl rules --on WH022b` turns it on.

```ts
export async function page(id) {
  const user = await prisma.user.findFirst({ where: { id } })
  const teams = await prisma.team.findMany({ where: { owner: id } })
  return { user, teams }
}
```

**Left alone:** a question that uses the answer before it, or that comes after a check of it.

<a id="wh022c"></a>

### WH022c: As many requests at once as a list is long

`Promise.all` starts every request at the same moment. A list of 5,000 sends 5,000. It is Low for a database, whose own pool makes the rest wait.

```ts
export async function check(urls) {
  return Promise.all(urls.map((url) => fetch(url)))
}
```

**Left alone:** lists written out in the code, lists cut into parts, and requests that go through a limiter.

<a id="wh023"></a>

### WH023: Polling that can overlap or never end

A timer asks again before the last answer is back, or a loop asks and waits with nothing that makes it give up.

```ts
export function watch(id, show) {
  return setInterval(async () => {
    show(await load(id))
  }, 2000)
}
```

**Left alone:** timers that check whether the last turn is done or run every 30 seconds or less often, and loops that count or look at the clock.

## Trying again after a failure

<a id="wh007"></a>

### WH007: Swallowed error in a retry loop

The loop tries again after a failure and never says that anything failed, not even after the last try.

```ts
export async function saveRow(row) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await store.save(row)
      return
    } catch {}
  }
}
```

**Left alone:** loops that log or keep the error, and code after the loop that throws or gives back whether it worked.

<a id="wh012a"></a>

### WH012a: Retry with no limit

If the failure doesn't go away, the loop tries for ever.

```ts
export async function start() {
  while (true) {
    try {
      return await connect()
    } catch (error) {
      log(error)
      await sleep(1000)
    }
  }
}
```

**Left alone:** loops that count their tries, look at the clock, or can be stopped from outside.

<a id="wh012b"></a>

### WH012b: Retry with no wait

The next try starts right after the failure, when the service is most likely still down.

```ts
export async function record(id) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await charge(id)
    } catch (error) {
      log(error)
    }
  }
}
```

**Left alone:** loops that try something else each time, such as another name, or go on after one kind of error only.

<a id="wh016"></a>

### WH016: Retry with no time limit, or the same wait for everybody

A request with no time limit can hang, and then the retry never starts. That is Medium. When every client waits equally long, they all come back at the
same moment. That is Low.

```ts
export async function load(url) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await fetch(url)
    } catch (error) {
      log(error)
      await sleep(100 + Math.random() * 100)
    }
  }
}
```

**Left alone:** requests with a time limit or a signal that stops them, and waits with something random in them.

<a id="wh020"></a>

### WH020: Retries on top of retries

Something that tries again calls something else that tries again, and the tries multiply. Five tries of a job with four tries of a request in it
are twenty requests to a service that is already in trouble. Whorl follows the calls and tells how many tries they make together. It reports more
than 10. It knows loops with a `try` in them, functions that are handed what to try, the packages `exponential-backoff`, `p-retry`,
`async-retry`, `ts-retry-promise` and `@lifeomic/attempt`, and the `attempts` of a Bull or BullMQ queue. When a number isn't in the code, it
counts two tries, says "at least", and is less sure.

```ts
import { Queue, Worker } from 'bullmq'
import { backOff } from 'exponential-backoff'

const mails = new Queue('mails', { defaultJobOptions: { attempts: 5 } })

new Worker('mails', async (job) => {
  await send(job.data)
})

async function send(mail) {
  await backOff(() => fetch('https://mail.example.com', { method: 'POST', body: mail }), { numOfAttempts: 4 })
}
```

**Left alone:** an inner retry whose last error goes no further, so that the outer one has nothing to try again, and two retries that each wait for
an error of their own. A retry with no limit at all is [WH012a](#wh012a).

## Files that lean on each other

<a id="wh010"></a>

### WH010: Files that import each other in a circle

Each file needs the others before it can load. When one of them uses an import right away, and not only in its functions, it depends on which file
is loaded first whether that import is there yet. Those circles are Medium. When every import is only used later, inside functions, it mostly
works, and the circle is Low. Many files that can all reach each other count as one circle, and Whorl shows the shortest way round.

```ts
import { Base } from './WH010/base'

export class Cart extends Base {}

export const isCart = (value) => value instanceof Cart
// file: base.ts
import { isCart } from '../WH010'

export class Base {
  same(other) {
    return isCart(other)
  }
}
```

**Left alone:** imports that only stand for a type, since they are gone when the code runs. Also `import()` inside a function, which waits until
everything has loaded.

<a id="wh011"></a>

### WH011: A file in the middle of everything

Many files need this one, and it needs many files itself. A change in any of those can reach it, and through it all the others. It
counts from 15 files on each side, and only when 95 of 100 files in the repo have fewer. The picture shows the files on both sides, put
together by folder.

```ts
import { part as part1 } from './WH011/part1'
import { part as part2 } from './WH011/part2'
import { part as part3 } from './WH011/part3'
import { part as part4 } from './WH011/part4'
import { part as part5 } from './WH011/part5'
import { part as part6 } from './WH011/part6'
import { part as part7 } from './WH011/part7'
import { part as part8 } from './WH011/part8'
import { part as part9 } from './WH011/part9'
import { part as part10 } from './WH011/part10'
import { part as part11 } from './WH011/part11'
import { part as part12 } from './WH011/part12'
import { part as part13 } from './WH011/part13'
import { part as part14 } from './WH011/part14'
import { part as part15 } from './WH011/part15'
import { part as part16 } from './WH011/part16'
export const shop = () => [part1, part2, part3, part4, part5, part6, part7, part8, part9, part10, part11, part12, part13, part14, part15, part16]
// file: part1.ts to part16.ts
export const part = 1
// file: page1.ts to page16.ts
import { shop } from '../WH011'

export const page = () => shop()
```

**Left alone:** a file that many others need and that needs few itself, such as a list of colors. Also one that needs many and that few
others need, such as a page. Tests don't count, and neither do imports of types alone.

<a id="wh014"></a>

### WH014: Apps that ask each other in a circle

One app sends a request to another, and that one sends a request back, perhaps through a third. None of them works while another is down.
When one gets slow, the others wait for it. An app is a folder that is started or deployed by itself, as on the first picture of the map.
Whorl knows which app a request goes to by the route in its address.

```ts
// two apps in one repo
// file: orders/package.json
{ "name": "orders", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: orders/main.ts
import express from 'express'

const app = express()

app.get('/orders/open', async (req, res) => {
  const answer = await fetch(`${process.env.OTHER_URL}/stock/levels`)
  res.json(await answer.json())
})
// file: stock/package.json
{ "name": "stock", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.1.0" } }
// file: stock/main.ts
import express from 'express'

const app = express()

app.get('/stock/levels', async (req, res) => {
  const answer = await fetch(`${process.env.OTHER_URL}/orders/open`)
  res.json(await answer.json())
})
```

**Left alone:** an app that asks itself, a service outside the repo, and an answer that comes back through a queue, since nobody waits for that.

## React effects

<a id="wh017"></a>

### WH017: Timer or listener with no cleanup

The effect starts a timer or a listener and gives back nothing that stops it. Each time the effect runs, one more is added.

```ts
export function Keys({ onKey }) {
  useEffect(() => {
    document.addEventListener("keydown", onKey)
  }, [onKey])
}
```

**Left alone:** timers and listeners outside React effects, since they often last as long as the program.

<a id="wh018"></a>

### WH018: Effect that sets what makes it run again

The effect sets a value that it also waits for, to something new each time. It runs again and again.

```ts
export function Items() {
  const [items, setItems] = useState([])
  useEffect(() => {
    setItems(items.filter(Boolean))
  }, [items])
  return items
}
```

**Left alone:** effects that set the value only under a condition, or always to the same thing.

## Statuses and flags

<a id="wh024"></a>

### WH024: Answer that every request works out again at once

A request looks in a cache, asks the database when nothing is there, and puts the answer in the cache. That is fine for one request. When a
hundred come in the moment the answer expires, all of them find nothing and ask the database at once. Here that happens each minute.

```ts
import express from 'express'

const app = express()

app.get('/prices', async (req, res) => {
  const known = await redis.get('prices')
  if (known) return res.json(JSON.parse(known))
  const prices = await prisma.price.findMany()
  await redis.set('prices', JSON.stringify(prices), 'EX', 60)
  res.json(prices)
})
```

It only matters with many visitors, so this rule is off until you turn it on: `WH024 = "on"` under `[rules]`.

**Left alone:** a function with a lock or one that gives an older answer in the meantime, addresses that only a timer or another program asks
(`/cron/…`), and work between the two that never leaves the program.

<a id="wh025"></a>

### WH025: Query by a column without an index

A query looks for rows by a column, and no index in the Prisma schema starts with it. The database may then go through the whole table each time.
An index over two columns helps only who knows the first: here it finds the orders of a shop, and not those of a customer.

```ts
// file: schema.prisma
model Order {
  id         String @id
  shopId     String
  customerId String

  @@index([shopId, customerId])
}
// file: orders.ts
export const ordersOf = (customerId: string) => prisma.order.findMany({ where: { customerId } })
```

Each table and set of columns is told once, at the first query, which lists the others. It is Low, since the code can't say how big a table is.

**Left alone:** a condition that has more than columns, such as `OR` or another table, one that is only about a true or false or a status, and code in
folders for scripts, seeds and migrations. MySQL makes an index for each link between tables by itself, and Whorl counts it.

<a id="wh027"></a>

### WH027: Status changed without a look at the one before

A request sets the status of a row to a fixed value, and nothing on the way asks what the status is now. The change isn't limited to rows with a
certain status either. Here an order that has already shipped can still be cancelled.

```ts
import express from 'express'

const app = express()

app.post('/orders/:id/cancel', async (req, res) => {
  const order = await prisma.order.findUnique({ where: { id: req.params.id } })
  if (!order) return res.status(404).end()
  await prisma.order.update({ where: { id: order.id }, data: { status: 'cancelled' } })
  res.end()
})

app.post('/orders/:id/ship', async (req, res) => {
  await prisma.order.updateMany({ where: { id: req.params.id, status: 'paid' }, data: { status: 'shipped' } })
  res.end()
})
```

Whorl starts at web routes and tRPC mutations, also when the change is up to three calls further. It reads Prisma's `update` and `updateMany`, and
`UPDATE` in SQL. It takes a field for a status when its name ends in status, state, stage or phase.

**Left alone:** a status that only ever gets one value, one that the request itself brings, and a job or a script that writes down how its own work
ended.

<a id="wh030"></a>

### WH030: True/false flags that act as one status

Two or more flags of a React component or a class that are set together, where one goes on as the other goes off. With three flags or more, one
condition that reads them all is enough. Each new flag doubles the combinations, and most of them mean nothing.

```ts
export function usePeople() {
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)
  async function refresh() {
    setFailed(false)
    setLoading(true)
    const people = await load("people")
    setLoading(false)
    if (!people) stop()
  }
  function stop() {
    setFailed(true)
    setLoading(false)
  }
  return { loading, failed, refresh }
}
```

It is one level lower when the flags are only read together, or when no code swaps one for the other.

**Left alone:** two flags that can both be on, flags that are always reset to the same values, and flags in a store or a reducer.

<a id="wh031"></a>

### WH031: Flags that contradict each other

Three places or more set two flags together and never turn both on. Then another place turns one on and says nothing of the other, so both can be
on at once. Here `again()` waits for an answer while the page still says that the last one failed.

```ts
export function useChat() {
  const [waiting, setWaiting] = useState(false)
  const [failed, setFailed] = useState(false)
  function say(text) {
    setFailed(false)
    setWaiting(true)
    send(text)
  }
  function fail() {
    setWaiting(false)
    setFailed(true)
  }
  function clear() {
    setWaiting(false)
    setFailed(false)
  }
  function again() {
    setWaiting(true)
    resend()
  }
  return { waiting, failed, say, fail, clear, again }
}
```

**Left alone:** a function that looks at the other flag anywhere, and pairs that only two places set together.

<a id="wh034"></a>

### WH034: Status that its type doesn't have

A value is compared with a status that its type doesn't have, or is set to one. The comparison is never true, and nothing else in the code knows
the status that was set. Here the type says `cancelled` and the code says `canceled`, so a cancelled order still ships.

```ts
type Order = { id: string; status: 'open' | 'paid' | 'cancelled' }

export function ship(order: Order) {
  if (order.status === 'canceled') {
    return
  }
  send(order.id)
}
```

TypeScript finds this too when it checks the file. It can't when the type is only `string`. There Whorl points out a status that is spelled in
two ways for the same field, such as `'in-progress'` in one function and `'in_progress'` in another.

**Left alone:** a value whose type the code doesn't say, a function that knows both spellings, and two types with the same name.

<a id="wh035"></a>

### WH035: Status that is asked for and never set

The code asks whether a row has a status, and no code ever gives a row that status. What comes after the question never happens. Here the list of
bounced invitations is always empty: `BOUNCED` is in the schema, and nothing sets it.

```ts
// file: schema.prisma
enum InviteStatus {
  PENDING
  SENT
  BOUNCED
}

model Invite {
  id     String       @id
  status InviteStatus @default(PENDING)
}
// file: invites.ts
export async function sendInvite(id) {
  await prisma.invite.update({ where: { id }, data: { status: 'SENT' } })
}

export const bouncedInvites = () => prisma.invite.findMany({ where: { status: 'BOUNCED' } })
```

**Left alone:** a status that nothing asks for, a table where some code sets a status that Whorl can't read (such as `data: input`), and a schema
that isn't Prisma's.

<a id="wh036"></a>

### WH036: Branch that forgets a status

A `switch` or an `if` gives a value for three or more of a type's statuses. For the ones it leaves out, the function ends without a value, or a
variable never gets one. Here a refunded order has no label.

```ts
type OrderStatus = 'open' | 'paid' | 'shipped' | 'refunded'

export function label(status: OrderStatus) {
  switch (status) {
    case 'open':
      return 'Waiting for payment'
    case 'paid':
      return 'Paid'
    case 'shipped':
      return 'On its way'
  }
}
```

The statuses can come from a type, an `enum`, a constant list or a `z.enum`, in any file.

**Left alone:** a branch with a `default` or an `else`, one that only does things and gives no value, and one where the function mentions the
status somewhere else.

<a id="wh037"></a>

### WH037: Status that can be any text

The type of a status is `string`, while two functions or more compare it with three or more names. The code knows the names and the type doesn't,
so nothing notices one that is misspelled or forgotten.

```ts
interface Job {
  id: string
  status: string
}

export function label(job: Job) {
  if (job.status === 'queued') return 'Waiting'
  if (job.status === 'running') return 'Busy'
  return 'Done'
}

export function mayStop(job: Job) {
  return job.status !== 'finished'
}
```

**Left alone:** a field whose name doesn't say that it holds a status, a kind or a mode, one that only one function looks at, and one that the
code also sets to something other than a fixed text.

<a id="wh039"></a>

### WH039: Status that is set without its time

One place sets a status together with the time it happened, and another place sets only the status. The row then says that something happened
and not when, or it still has the time of an earlier round. Here a contract that the office signs has no `signedAt`.

```ts
export async function sign(id) {
  await prisma.contract.update({ where: { id }, data: { status: 'SIGNED', signedAt: new Date() } })
}

export async function signForOffice(id) {
  await prisma.contract.update({ where: { id }, data: { status: 'SIGNED' } })
}
```

A status and a time belong together when they have the same name: `SIGNED` and `signedAt`, or `archived` and `archived_at`.

**Left alone:** a call that names the time anywhere, one where some fields come from elsewhere (`...input`), a time that the database fills in, and
tests and seed files.

<a id="wh040"></a>

### WH040: Job that overwrites what a request has set

A person changes a status while a background job works on the same row. When the job is done, it sets a status of its own, and its query doesn't
ask what the status is by then. What the person did is lost. Here somebody cancels an export, and it still ends up as done.

```ts
import express from 'express'
import { Worker } from 'bullmq'

const app = express()

app.post('/exports/:id/cancel', async (req, res) => {
  await prisma.export.update({ where: { id: req.params.id }, data: { status: 'CANCELLED' } })
  res.end()
})

new Worker('exports', async (job) => {
  const file = await writeFile(job.data.id)
  await prisma.export.update({ where: { id: job.data.id }, data: { status: 'DONE', file } })
})
```

Whorl reads Prisma calls and SQL. A job is what a queue, an event or a timer starts. The finding leads from the request to the job, each on its
own picture.

**Left alone:** a query that asks for the status, a version or a time of change (`where: { id, status: 'RUNNING' }`), a change in a transaction, a
job that looks at that status earlier in the same function, and a status that jobs set too.

## Where the app runs

These look at the code and at the files that deploy it, so a finding has a line in both. They need to know which app each part runs, which
`whorl platform` lists.

<a id="wh042"></a>

### WH042: Job queue on a store that removes keys when full

BullMQ and Bull keep their jobs as keys in Redis. A Redis that is full either refuses new keys or removes old ones, as its `maxmemory-policy` says.
With `allkeys-…`, a waiting job can be removed and nothing says so. With `volatile-…`, the mark of a job that is being done can be, and then
the job runs twice. ElastiCache and Memorystore come with `volatile-lru`, so the finding is there when no file says anything, and links to
where the cloud writes that down.

```ts
// an app, and what it runs on
// file: mail/package.json
{ "name": "mail", "scripts": { "start": "node main.js" }, "dependencies": { "bullmq": "^5.0.0" } }
// file: mail/Dockerfile
FROM node:22
// file: mail/main.ts
import { Worker } from 'bullmq'

new Worker('mail', (job) => send(job.data), { connection: { host: process.env.REDIS_HOST } })
// file: mail/main.tf
resource "aws_elasticache_cluster" "jobs" {
  cluster_id = "mail-jobs"
  engine     = "redis"
}

resource "aws_lambda_function" "mail" {
  function_name = "mail"
  image_uri     = "acme/mail:1"
  environment {
    variables = { REDIS_HOST = aws_elasticache_cluster.jobs.cache_nodes[0].address }
  }
}
```

**Left alone:** a store with `noeviction`, one whose setting is made elsewhere, a Redis in a container without a limit, and an app that also
uses a store that keeps all keys, since the queue may be in that one.

<a id="wh043"></a>

### WH043: Worker that stands still between requests

A queue's worker or a timer starts its work by itself. On Lambda, and on Cloud Run as it comes, a program only has a CPU while it answers a request.
So the worker stops in the middle of a job, the timer doesn't go off, and both go on when the next request happens to come. Whorl knows the
workers of BullMQ, Bull, NestJS, pg-boss, Graphile Worker, Temporal and Agenda, and the timers of `node-cron`, `cron` and `node-schedule`.

```ts
// an app, and what it runs on
// file: news/package.json
{ "name": "news", "scripts": { "start": "node main.js" }, "dependencies": { "node-cron": "^4.0.0" } }
// file: news/Dockerfile
FROM node:22
// file: news/main.ts
import cron from 'node-cron'

cron.schedule('0 6 * * *', () => sendNews())
// file: news/main.tf
resource "google_cloud_run_v2_service" "news" {
  name = "news"
  template {
    containers {
      image = "acme/news:1"
    }
  }
}
```

**Left alone:** a Cloud Run service that keeps its CPU, one with `resources` that don't say it, since Terraform then keeps the CPU on, and an app
that also runs somewhere that never stands still.

<a id="wh044"></a>

### WH044: Platform that gives up before the code does

The code gives a request a time limit, and what it runs on, or the load balancer before it, has a shorter one. So the limit in the code is never
reached. Whoever asked gets an error, and on Lambda the program ends before it can handle the failure. When no file has the setting, Whorl
takes what the cloud does by itself: 3 seconds on Lambda, 60 on a load balancer, 30 on an HTTP API and 5 minutes on Cloud Run.

```ts
// an app, and what it runs on
// file: rates/package.json
{ "name": "rates", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.0.0" } }
// file: rates/Dockerfile
FROM node:22
// file: rates/main.ts
export async function handler() {
  const answer = await fetch('https://rates.example.com', { signal: AbortSignal.timeout(10_000) })
  return answer.json()
}
// file: rates/main.tf
resource "aws_lambda_function" "rates" {
  function_name = "rates"
  image_uri     = "acme/rates:1"
}
```

**Left alone:** behind a load balancer or on Cloud Run, a wait that no request waits for. Also a setting whose value isn't known, and a `timeout` on a
call that doesn't lead to a package for requests, since it may mean something else.

<a id="wh045"></a>

### WH045: Setting that the code reads and nothing sets

The code reads a setting from `process.env` and counts on it, and the files that deploy the app never give it. It is undefined there, so the app
may ask `https://undefined/today`. Whorl also says so when the code only hands the setting on, but the platform has one that is spelled nearly
the same.

```ts
// an app, and what it runs on
// file: fares/package.json
{ "name": "fares", "scripts": { "start": "node main.js" }, "dependencies": { "express": "^5.0.0" } }
// file: fares/Dockerfile
FROM node:22
// file: fares/main.ts
export async function handler() {
  const answer = await fetch(`https://${process.env.FARES_HOST}/${process.env.CURRENCY || 'EUR'}`)
  return answer.json()
}
// file: fares/main.tf
resource "aws_lambda_function" "fares" {
  function_name = "fares"
  image_uri     = "acme/fares:1"
  environment {
    variables = { CURRENCY = "USD" }
  }
}
```

**Left alone:** a setting with a fallback, or one that the code looks at first, also when it then refuses the request. One that a Dockerfile or a secret gives. Those that a cloud sets
itself, such as `PORT` and `AWS_REGION`. And a whole app when some of its settings come from an `.env` file or a list that isn't in the files.

## Code that does nothing

<a id="wh004"></a>

### WH004: Code that can never run

Code in a loop that comes after a `return`, `break`, `continue` or `throw`, or behind a condition that is always the same. For now, Whorl looks for this in
loops only.

```ts
export function countNew(rows) {
  let skipped = 0
  for (const row of rows) {
    if (row.old) {
      continue
      skipped++
    }
    save(row)
  }
  return skipped
}
```

**Left alone:** functions declared below a `return`, and cases that only say "this can't happen".

<a id="wh009"></a>

### WH009: Function that nothing uses

A function that isn't exported, or a private method, whose name is nowhere else in its file.

```ts
function total(rows) {
  return rows.length
}

export const size = 3
```

**Left alone:** exported functions, since a framework or another package may call them.

## The statuses in your code

This is a list, not a problem. Under **States** (press 4), the page shows the values that act as a state:

- a field with a few fixed names, such as `Order.status`
- a React state such as `useState<"form" | "busy" | "done">`, or a variable that several functions share
- a variable that says what the next turn of a loop does, such as `step`
- true/false flags that are set or read together

Open one to see its names and every line that sets or compares it. Each has a score, with what it is made of. From 5 it is a state machine. At 3 or
4 it is a possible one and drawn faint, for example when nothing in your code sets it and a database might.

**Left out:** a value that nothing changes, such as a button's `variant`, and a variable that only one function sees, unless a loop there goes through steps with it.

**What Stripe keeps:** when your code asks for the state of a payment or a subscription, such as `past_due`, that is on the list too. Its picture
shows how Stripe moves it, from Stripe's documentation, and which states your code names. One that says "not named here" isn't a problem by
itself, since a `default` may take care of it.

## Change a rule, or correct a finding

- **Turn a rule off or on:** `engine/whorl rules --off WH004`. The setting goes in `.whorl/config.toml`, which your team commits. You can also change a
  rule's level there, or keep it out of some folders.
- **Say that a finding is wrong or meant:** `engine/whorl dismiss <id> --reason intended`, or a comment in the code:
  `// whorl-ignore WH001: reason="ends with the worker"`. It comes back when that code changes.

The details are in [the rules' README](../engine/whorl_core/rules/README.md).

## What it can't see yet

- **TypeScript and Python** (`.ts`, `.tsx` and `.py`). Plain JavaScript files aren't read yet. Python files are on the map, but most rules still
  look at TypeScript only. On Python code these work: [WH001](#wh001), [WH002](#wh002), [WH003](#wh003), [WH004](#wh004), [WH007](#wh007),
  [WH010](#wh010), [WH011](#wh011) and [WH015](#wh015).
- **Whorl goes by names, not types.** It knows `prisma.user.findUnique` asks a database because of how it's written. A method on a value whose type
  isn't clear from its name can be missed.
- **It reads the code and doesn't run it.** It can't know how long a list gets or how fast a service answers.
