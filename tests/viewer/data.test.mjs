// The Shopfront fixture holds everything the demo's sample data does, and the viewer's loader gets all of it back.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { readDemo, renameIds } from '../../fixtures/shopfront/from-demo.mjs';
import { load } from '../../viewer/src/data/load.js';

const at = name => fileURLToPath(new URL(`../../fixtures/shopfront/${name}`, import.meta.url));
const read = name => JSON.parse(fs.readFileSync(at(name), 'utf8'));

test('the fixture is what the demo produces, byte for byte', () => {
  execFileSync(process.execPath, [at('from-demo.mjs'), '--check'], { stdio: 'pipe' });
});

const demo = renameIds(readDemo()), loaded = load(read('graph.json'), read('findings.json'));

// Two things in the demo's tables are left out on purpose.
for (const g of Object.values(demo.G)) {
  if (!g.code) continue;
  // A second copy of the source, which nothing reads: CODE has the same lines.
  assert.deepEqual(g.code, demo.CODE[g.file].lines);
  delete g.code;
}
// The key of the demo's fix preview. Whorl surfaces issues and never previews a fix.
for (const f of demo.F) delete f.fix;

for (const table of Object.keys(demo)) {
  test(`loading the fixture gives back the demo's ${table}`, () => assert.deepEqual(loaded[table], demo[table]));
}

test('no LM rule id is left', () => {
  for (const name of ['graph.json', 'findings.json']) assert.doesNotMatch(fs.readFileSync(at(name), 'utf8'), /\bLM\d|\blm-/);
});
