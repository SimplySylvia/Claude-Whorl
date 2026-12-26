/** A request is walked through its flow from the code alone. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { walkCode } from '../../viewer/src/model/walk-code.js';

/** A request with a loop, a way out by an error, and a job that it hands out. The job hands work back to itself. */
const G = {
  list: {
    title: 'GET /orders',
    nodes: [
      { id: 'in', kind: 'entry', label: 'GET /orders' },
      { id: 'throw', kind: 'exit', label: 'Throw NotFound' },
      { id: 'check', label: 'check()', sub: 'auth.ts · L3' },
      { id: 'each', kind: 'loop', label: 'for order of orders' },
      { id: 'add', label: 'mails.add' },
      { id: 'mails', kind: 'flow', label: 'mails', child: 'job' },
      { id: 'out', kind: 'exit', label: 'Reply' },
    ],
    edges: [
      { f: 'in', t: 'throw' }, { f: 'in', t: 'check' }, { f: 'check', t: 'each' }, { f: 'each', t: 'add' },
      { f: 'add', t: 'each', k: 'back' }, { f: 'add', t: 'mails', k: 'emits' }, { f: 'add', t: 'out' },
    ],
  },
  job: {
    title: 'mails',
    nodes: [{ id: 'in', kind: 'entry', label: 'mails' }, { id: 'send', label: 'send()' }, { id: 'again', kind: 'flow', label: 'mails', child: 'job' }],
    edges: [{ f: 'in', t: 'send' }, { f: 'send', t: 'again', k: 'emits' }],
  },
  alone: { title: 'GET /', nodes: [{ id: 'in', kind: 'entry', label: 'GET /' }], edges: [] },
  system: { title: 'shop', nodes: [{ id: 'web', kind: 'service', label: 'web' }], edges: [] },
};

test('it goes to the reply through the most boxes, and then on with the job it handed out', () => {
  const { title, steps } = walkCode(G, 'list');
  assert.equal(title, 'GET /orders');
  assert.deepEqual(steps.map(s => [s.g, s.n, s.from, s.txt]), [
    ['list', 'in', undefined, 'GET /orders comes in.'],
    ['list', 'check', 'in', 'check() · auth.ts · L3'],
    ['list', 'each', 'check', 'It goes round: for order of orders.'],
    ['list', 'add', 'each', 'mails.add'],
    ['list', 'mails', 'add', 'It hands work to mails, and goes on.'],
    ['list', 'out', 'add', 'The reply goes out.'],
    ['job', 'in', undefined, 'Later, mails picks it up.'],
    ['job', 'send', 'in', 'send()'],
    ['job', 'again', 'send', 'It hands work to mails, and goes on.'],
  ]);
});

test('a way that ends with the reply wins from a longer one that ends with an error', () => {
  const nodes = [G.list.nodes[0], G.list.nodes[1], G.list.nodes[2], G.list.nodes[6]];
  const edges = [{ f: 'in', t: 'check' }, { f: 'check', t: 'throw' }, { f: 'in', t: 'out' }];
  assert.deepEqual(walkCode({ a: { title: 'a', nodes, edges } }, 'a').steps.map(s => s.n), ['in', 'out']);
});

test('there is nothing to walk where no work comes in, or where it goes nowhere', () => {
  assert.equal(walkCode(G, 'system'), null);
  assert.equal(walkCode(G, 'alone'), null);
});
