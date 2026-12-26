---
type: regex
target: { source: file, path: pr.md }
pattern: '<!-- whorl:picture [\w-]+ -->\n!\[[^\]]{40,}\]\([^)]+\.png\)\n<!-- /whorl:picture -->'
weight: 2
---
