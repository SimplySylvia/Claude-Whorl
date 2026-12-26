// Requests that set the status of a row, whatever it is by then.
import express from 'express'

const app = express()
const answer = (res, status = 200) => res.status(status).end()

app.post('/orders/:id/cancel', async (req, res) => {
  if (!req.user) return res.status(401).json({ status: 401 })
  const order = await prisma.order.findUnique({ where: { id: req.params.id } })
  if (!order) return answer(res, 404)
  await prisma.order.update({ where: { id: order.id }, data: { status: 'cancelled' } }) // WH027
  answer(res)
})

app.post('/orders/:id/ship', async (req, res) => {
  const order = await prisma.order.findFirst({ where: { id: req.params.id, status: 'paid' } })
  if (order) await prisma.order.update({ where: { id: order.id }, data: { status: 'shipped' } })
  answer(res)
})

app.post('/payments/failed', async (req, res) => {
  await paymentFailed(req.body)
  answer(res)
})

async function paymentFailed({ invoice, reason }) {
  return prisma.invoice.update({ // WH027
    where: { id: invoice },
    data: { state: InvoiceState.FAILED, reason },
  })
}

app.post('/payments/done', async (req, res) => {
  await prisma.invoice.updateMany({ where: { id: req.body.invoice, state: 'OPEN' }, data: { state: InvoiceState.PAID } })
  answer(res)
})

app.post('/tickets/:id/close', async (req, res) => {
  await pool.query("UPDATE tickets SET status = 'closed', closed_at = now() WHERE id = $1", [req.params.id]) // WH027
  answer(res)
})

app.post('/tickets/:id/open', async (req, res) => {
  await pool.query("UPDATE tickets SET status = 'open' WHERE id = $1 AND status = 'new'", [req.params.id])
  answer(res)
})

export const invites = router({
  decline: procedure.mutation(async ({ input }) => {
    await prisma.invite.update({ where: { token: input.token }, data: { status: 'DECLINED' } }) // WH027
  }),
  accept: procedure.mutation(async ({ input }) => {
    const invite = await prisma.invite.findUnique({ where: { token: input.token } })
    if (invite.status !== 'PENDING') return
    await prisma.invite.update({ where: { token: input.token }, data: { status: 'ACCEPTED' } })
  }),
})

app.post('/webhook', async (req, res) => {
  switch (req.body.type) {
    case 'paid':
      await invoicePaid(req.body.id)
      break
    case 'refused':
      await invoiceRefused(req.body.id)
      break
  }
  answer(res)
})

async function invoicePaid(id) {
  const invoice = await prisma.invoice.findUnique({ where: { id } })
  if (invoice.state === 'OPEN') await prisma.invoice.update({ where: { id }, data: { state: InvoiceState.PAID } })
}

async function invoiceRefused(id) {
  await prisma.invoice.update({ where: { id }, data: { state: InvoiceState.REFUSED } }) // WH027
}
