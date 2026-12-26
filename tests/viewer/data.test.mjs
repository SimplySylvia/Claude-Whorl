/** The Shopfront sample holds everything the demo's data does, and the viewer's loader gets all of it back. */

import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { readDemo, renameIds, surface } from '../../fixtures/shopfront/from-demo.mjs';
import { load } from '../../viewer/src/data/load.js';

/**
 * Find a file of the sample.
 *
 * Parameters
 * ----------
 * name : string
 *     Its name.
 *
 * Returns
 * -------
 * string
 *     The full path.
 */
const at = name => fileURLToPath(new URL(`../../fixtures/shopfront/${name}`, import.meta.url));

/**
 * Read one of the sample's data files.
 *
 * Parameters
 * ----------
 * name : string
 *     Its name.
 *
 * Returns
 * -------
 * Object
 *     What it holds.
 */
const read = name => JSON.parse(fs.readFileSync(at(name), 'utf8'));

test('the fixture is what the demo produces, byte for byte', () => {
  execFileSync(process.execPath, [at('from-demo.mjs'), '--check'], { stdio: 'pipe' });
});

/** The demo's own tables, and the ones the loader makes from the sample. */
const { TRACE, ...rest } = surface(renameIds(readDemo())),
  demo = { ...rest, TRACES: [TRACE] }, // the demo has one trace, and a map one for each request
  loaded = load(read('graph.json'), read('findings.json'));

for (const table of Object.keys(demo)) {
  test(`loading the fixture gives back the demo's ${table}`, () => assert.deepEqual(loaded[table], demo[table]));
}

test('no finding says what to write instead', () => {
  const said = JSON.stringify(read('findings.json').findings);
  assert.doesNotMatch(said, /missing: |\bfix(es)? |\b(Add|Move|Use|Stop|Cap|Collapse|Derive|Type|Fetch) [a-z]/);
});

test('no LM rule id is left', () => {
  for (const name of ['graph.json', 'findings.json']) assert.doesNotMatch(fs.readFileSync(at(name), 'utf8'), /\bLM\d|\blm-/);
});
