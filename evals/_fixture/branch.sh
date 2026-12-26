#!/usr/bin/env bash
# Seed the small shop with a branch that changes it: branch.sh <retry|path|rename>. HEAD is on the branch, one commit after main.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
bash "$here/make.sh"

# save <title>: commit everything.
save() {
  git add -A
  git -c commit.gpgsign=false commit -qm "$1"
}

case $1 in
  retry)
    cat > src/pay.ts <<'TS'
import { gateway, log } from "./gateway"

/** Take the payment for an order. */
export async function takePayment(order: { id: string; total: number }) {
  while (true) {
    try {
      return await gateway.charge(order.id, order.total)
    } catch (error) {
      log("charge failed", error)
    }
  }
}
TS
    save "Take payments"
    git checkout -qb change
    cat > src/pay.ts <<'TS'
import { gateway, log, wait } from "./gateway"

/** Take the payment for an order. Gives up after five tries. */
export async function takePayment(order: { id: string; total: number }) {
  for (let attempt = 1; attempt <= 5; attempt++) {
    try {
      return await gateway.charge(order.id, order.total)
    } catch (error) {
      log("charge failed", error)
      if (attempt === 5) throw error
      await wait(200 * attempt)
    }
  }
}
TS
    save "Stop charging after five tries"
    ;;
  path)
    printf '%s\n' '{ "name": "shop", "scripts": { "start": "node dist/server.js" }, "dependencies": { "express": "5", "pg": "8", "@sendgrid/mail": "8" } }' > package.json
    cat > src/server.ts <<'TS'
import express from "express"
import { Pool } from "pg"

const app = express()
const pool = new Pool()

app.post("/orders", async (req, res) => {
  const order = await pool.query("insert into orders (id) values ($1) returning *", [req.body.id])
  res.json(order.rows[0])
})
TS
    save "Place orders"
    git checkout -qb change
    cat > src/server.ts <<'TS'
import express from "express"
import mail from "@sendgrid/mail"
import { Pool } from "pg"

const app = express()
const pool = new Pool()

app.post("/orders", async (req, res) => {
  const order = await pool.query("insert into orders (id) values ($1) returning *", [req.body.id])
  await mail.send({ to: req.body.email, from: "shop@example.com", subject: "Your order", text: order.rows[0].id })
  res.json(order.rows[0])
})
TS
    save "Mail a receipt for each order"
    ;;
  rename)
    git checkout -qb change
    for file in src/orders.ts src/pages.ts; do
      sed 's/ordersPage/listOrders/g' "$file" > "$file.new" && mv "$file.new" "$file"
    done
    save "Call the orders page by what it does"
    ;;
  *)
    echo "branch.sh: retry, path or rename, not: $1" >&2
    exit 2
    ;;
esac
