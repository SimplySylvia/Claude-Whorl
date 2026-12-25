---
type: regex
target: { source: file, path: src/orders.ts }
pattern: 'for \(const order of orders\) \{\n    const customer = await db\.customer\.findUnique\('
weight: 2
---
