/** One step back gives the map of the commit before, and what the marks of the timeline say. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import zlib from 'node:zlib';
import { changedFiles, shareParts, stepBack, unpack, withVerdicts } from '../../viewer/src/data/past.js';
import { follow, largest, markDays, markHeight, markText, marksOf, namesBefore } from '../../viewer/src/model/timeline.js';

/** Two pictures and two files. */
const NOW = {
  map: {
    rest: { app: { name: 'x', edited: true } },
    pictures: new Map(['a', 'b'].map(id => [id, { graph: { id }, nodes: [], edges: [] }])),
    sources: { 'a.ts': { start_line: 1, lines: ['1', '2', '3', '4'] }, 'b.ts': { start_line: 1, lines: ['b'] } },
  },
  findings: { rules: {}, findings: [{ id: 'one', at: 'a.ts:1' }, { id: 'two', at: 'a.ts:2' }] },
};

/** What makes it the map of the commit before: `b` was `c`, and two places in `a.ts` had other lines. */
const STEP = {
  rest: { app: { name: 'x' } },
  pictures: [{ graph: { id: 'c' }, nodes: [], edges: [] }],
  order: [[1, 1, ['c']]],
  lines: { 'a.ts': [[3, 1, []], [0, 1, ['zero', 'one']]], 'c.ts': [[0, 0, ['c']]] },
  files: [[1, 1, ['c.ts']]],
  findings: [{ id: 'two', at: 'a.ts:3' }],
  found: [[0, 1, []]],
};

test('a step back changes what differs and keeps the rest', () => {
  const { map, findings } = stepBack(NOW, STEP);
  assert.deepEqual([...map.pictures.keys()], ['a', 'c']);
  assert.equal(map.pictures.get('a'), NOW.map.pictures.get('a'));
  assert.deepEqual(map.sources, { 'a.ts': { start_line: 1, lines: ['zero', 'one', '2', '3'] }, 'c.ts': { start_line: 1, lines: ['c'] } });
  assert.deepEqual([findings.findings, map.rest], [[{ id: 'two', at: 'a.ts:3' }], STEP.rest]);
  assert.deepEqual([...changedFiles(map, NOW.map)].sort(), ['a.ts', 'b.ts', 'c.ts']);
  assert.equal(NOW.map.sources['a.ts'].lines.length, 4);
});

test('a step is unpacked from the script it comes in', async () => {
  assert.deepEqual(await unpack(zlib.deflateSync(JSON.stringify(STEP)).toString('base64')), STEP);
});

test('a map takes the parts that another one has too', () => {
  const copy = structuredClone(NOW.map);
  copy.pictures.get('b').nodes.push({ id: 'b#1' });
  const shared = shareParts(copy, NOW.map);
  assert.equal(shared.pictures.get('a'), NOW.map.pictures.get('a'));
  assert.equal(shared.pictures.get('b'), copy.pictures.get('b'));
  assert.equal(shared.sources['a.ts'], NOW.map.sources['a.ts']);
});

test('a name that Claude gave today does not make a picture another one', () => {
  const map = box => ({ rest: {}, sources: {}, pictures: new Map([['a', { graph: { id: 'a' }, nodes: [box], edges: [] }]]) }),
    named = map({ id: 'a#1', llm_label: 'Pay', llm_summary: 'Charges the card.' });
  assert.equal(shareParts(map({ id: 'a#1' }), named).pictures.get('a'), named.pictures.get('a'));
});

test('a finding that is dismissed today is dismissed in the past', () => {
  const today = { findings: [{ id: 'one', status: 'dismissed', dismiss: { reason: 'intended' }, at: 'a.ts:9' }] };
  const { findings } = withVerdicts({ findings: [{ id: 'one', status: 'open', at: 'a.ts:1' }, { id: 'two', status: 'open' }] }, today);
  assert.deepEqual(findings, [{ id: 'one', status: 'dismissed', dismiss: { reason: 'intended' }, at: 'a.ts:1' }, { id: 'two', status: 'open' }]);
});

test('the newest map has a mark of its own unless it is of the newest commit', () => {
  const stops = [{ id: 'b', title: 'B' }, { id: 'a', title: 'A' }],
    titles = live => marksOf(stops, live).map(mark => mark.title);
  assert.deepEqual(titles({ commit: { id: 'b' } }), ['B', 'A']);
  assert.deepEqual(titles({ commit: { id: 'b' }, edited: true }), ['Now, not committed', 'B', 'A']);
  assert.deepEqual(titles({ commit: { id: 'c', title: 'C' } }), ['C', 'B', 'A']);
});

test('a mark says what its commit did, and is taller for a bigger change', () => {
  const mark = { title: 'Mend', files: 1, came: { high: 1, low: 2 }, went: {} };
  assert.equal(markText(mark), 'Mend · 1 file · new findings: 1 high, 2 low');
  assert.equal(markText({ title: 'Words', files: 0 }), 'Words · no code changed');
  assert.deepEqual([undefined, 9, 99, 1e9].map(markHeight), [6, 13, 20, 32]);
});

test('a day is written at its first commit, where there is room', () => {
  const noon = new Date(new Date().getFullYear(), 0, 5, 12) / 1000,
    marks = [9, 8, 8, 7, 7, 7, 1, 0].map(day => ({ at: noon + day * 86400 }));
  const days = markDays(marks, 3);
  assert.deepEqual([...days.keys()], [7, 2]);
  assert.match(days.get(7), /^\w{3} 5 Jan$/);
});

test('a picture is followed through its other names, both ways', () => {
  const marks = [{ moved: { c: 'b' } }, {}, { moved: { b: 'a' } }, {}];
  assert.deepEqual([follow(marks, 'c', 0, 3), follow(marks, 'c', 0, 2), follow(marks, 'a', 3, 0), follow(marks, 'x', 0, 3)], ['a', 'b', 'c', 'x']);
});

test('the names on an older commit are found over several moves', () => {
  const marks = [{ moved: { c: 'b' } }, {}, { moved: { b: 'a', y: 'x' } }, {}],
    before = namesBefore(marks, 0, 3);
  assert.deepEqual(['c', 'y', 'z'].map(before), ['a', 'x', 'z']);
  assert.equal(namesBefore(marks, 0, 2)('c'), 'b');
});

test('the largest commits between two are chosen, and stay in order', () => {
  const marks = [{ id: 'now', lines: 9 }, { id: '4', lines: 5 }, { id: '3', lines: 0 }, { id: '2', lines: 2 }, { id: '1', lines: 7 }, { id: '0', lines: 99 }];
  assert.deepEqual(largest(marks, 0, 5, 2), [1, 4]);
  assert.deepEqual(largest(marks, 0, 5, 9), [1, 3, 4]);
});
