/** What a commit changed is found by the code, and adding a change to a map gives the map itself. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { applyChange, takeApart } from '../../viewer/src/data/apply.js';
import { load, loadFrom } from '../../viewer/src/data/load.js';
import { keepPlaces } from '../../viewer/src/layout/keep.js';
import { compare } from '../../viewer/src/model/changes.js';

/** A file of code with two functions, the first with one inside it. */
const CODE = ['function a() {', '  function inner() {', '    one()', '  }', '  inner()', '}', 'function b() {', '  two()', '}'];

/**
 * Make a map of one file, `a.ts`, in a folder.
 *
 * Parameters
 * ----------
 * functions : Array<Array>
 *     The name, first line and last line of each function.
 * lines : Array<string>
 *     The code.
 *
 * Returns
 * -------
 * Object
 *     A graph.json. Each function's box is on the file's picture, and its own picture has a box for its last line but one.
 */
function map(functions, lines) {
  const pos = (x, y) => ({ x, y });
  return {
    schema_version: 1, graph_rev: lines.join(), app: { name: 'x' },
    graphs: [
      { id: 'dir', title: 'x', layer: 'L0', kind: 'folder' },
      { id: 'file', title: 'a.ts', layer: 'L1', kind: 'file', file: 'a.ts', start_line: 1 },
      ...functions.map(([name, start_line, end_line]) => ({ id: `fn-${name}`, title: `${name}()`, layer: 'L2', kind: 'function', file: 'a.ts', start_line, end_line })),
    ],
    nodes: [
      { id: 'dir#a.ts', kind: 'file', label: 'a.ts', pos: pos(0, 0), opens: ['file'] },
      ...functions.map(([name, line], i) => ({ id: `file#${name}`, kind: 'function', label: `${name}()`, lines: [line], pos: pos(0, i), opens: [`fn-${name}`] })),
      ...functions.map(([name, , end]) => ({ id: `fn-${name}#step`, kind: 'step', label: 'step', lines: [end - 1], pos: pos(0, 0) })),
    ],
    edges: [], loops: [], machines: [],
    sources: { 'a.ts': { start_line: 1, lines } },
  };
}

/** The map of `CODE`. */
const BEFORE = map([['a', 1, 6], ['inner', 2, 4], ['b', 7, 9]], CODE);

/**
 * Compare two maps the way the page does.
 *
 * Parameters
 * ----------
 * before : Object
 *     A graph.json.
 * after : Object
 *     The next.
 *
 * Returns
 * -------
 * Object
 *     What `compare` gives.
 */
const changed = (before, after) =>
  compare(load(before, { rules: {}, findings: [] }), load(after, { rules: {}, findings: [] }), new Set(['a.ts']));

/**
 * List the marked boxes.
 *
 * Parameters
 * ----------
 * boxes : Object
 *     From `compare`.
 *
 * Returns
 * -------
 * Array<string>
 *     Such as `file#a changed`, sorted.
 */
const marked = boxes => Object.entries(boxes).flatMap(([g, on]) => [...on].map(([n, how]) => `${g}#${n} ${how}`)).sort();

test('code that only moved has not changed', () => {
  const after = map([['a', 4, 9], ['inner', 5, 7], ['b', 11, 13]], ['// a note', '', '', ...CODE.slice(0, 6), '', ...CODE.slice(6)]);
  const { functions, boxes } = changed(BEFORE, after);
  assert.deepEqual([functions, boxes], [{ new: [], changed: [], gone: [] }, {}]);
});

test('a change inside a function is not a change of the one around it, and shows all the way up', () => {
  const { functions, boxes } = changed(BEFORE, map([['a', 1, 6], ['inner', 2, 4], ['b', 7, 9]], CODE.with(2, '    three()')));
  assert.deepEqual(functions, { new: [], changed: ['fn-inner'], gone: [] });
  assert.deepEqual(marked(boxes), ['dir#a.ts changed', 'file#inner changed', 'fn-inner#step changed']);
});

test('a new function and one that is gone are told apart', () => {
  const { functions, boxes } = changed(BEFORE, map([['a', 1, 6], ['inner', 2, 4], ['c', 7, 9]], CODE.with(6, 'function c() {')));
  assert.deepEqual([functions.new, functions.changed, functions.gone.map(f => f.title)], [['fn-c'], [], ['b()']]);
  assert.deepEqual(marked(boxes), ['dir#a.ts changed', 'file#c new']);
});

test('a finding that appears, closes or is dismissed is told', () => {
  const was = { G: {}, CODE: {}, F: [{ id: '1', status: 'open' }, { id: '2', status: 'open' }, { id: '3', status: 'dismissed' }] };
  const now = { G: {}, CODE: {}, F: [{ id: '2', status: 'dismissed' }, { id: '3', status: 'open' }, { id: '4', status: 'open' }] };
  const { findings } = compare(was, now, new Set());
  assert.deepEqual([findings.new, findings.gone.map(f => f.id)], [['3', '4'], ['1', '2']]);
});

test('a function that only has another place is not told, nor is a finding in it', () => {
  const file = (id, title, lines) => ({ [id]: { layer: 2, file: `${id}.ts`, start: 1, code: lines, title, nodes: [], edges: [] } }),
    finding = (id, place) => ({ id, rule: 'WH001', status: 'open', stack: [[place, []]] });
  const was = { G: { ...file('old', 'a()', ['1']), ...file('was', 'b()', ['2']) }, CODE: {}, F: [finding('x', 'old')] },
    now = { G: { ...file('new', 'a()', ['1']), ...file('is', 'b()', ['3']) }, CODE: {}, F: [finding('y', 'new')] },
    names = { new: 'old', is: 'was' };
  const { functions, findings } = compare(was, now, new Set(['old.ts', 'was.ts', 'new.ts', 'is.ts']), id => names[id] ?? id);
  assert.deepEqual([functions, findings], [{ new: [], changed: ['is'], gone: [] }, { new: [], gone: [] }]);
});

test('adding a change gives the next map', () => {
  const after = map([['a', 1, 6], ['c', 7, 9]], CODE.with(6, 'function c() {'));
  const { graphs, nodes, edges, loops, sources, ...rest } = after;
  const change = {
    rest, order: graphs.map(g => g.id), files: ['a.ts'], sources,
    pictures: ['file', 'fn-c'].map(id => ({ graph: graphs.find(g => g.id === id), nodes: nodes.filter(n => n.id.startsWith(`${id}#`)), edges: [] })),
  };
  const before = takeApart(BEFORE),
    next = applyChange(before, change);
  assert.deepEqual([next, [...next.pictures.keys()]], [takeApart(after), graphs.map(g => g.id)]);
  const none = { rules: {}, findings: [] },
    tables = loadFrom(next, none, [{ map: before, tables: load(BEFORE, none) }]);
  assert.deepEqual([tables, Object.keys(tables.G)], [load(after, none), graphs.map(g => g.id)]);
});

test('boxes keep their places, and a new one takes the nearest that is free', () => {
  const old = { nodes: [{ id: 'a', x: 0, y: 0 }, { id: 'b', x: 0, y: 1 }], _lay: { dir: 'LR', tracks: { columns: [9] } } };
  const gr = { nodes: [{ id: 'new', x: 0, y: 0 }, { id: 'b', x: 1, y: 0 }, { id: 'a', x: 1, y: 1 }] };
  keepPlaces(old, gr);
  assert.deepEqual(gr.nodes, [{ id: 'new', x: 0, y: 2 }, { id: 'b', x: 0, y: 1 }, { id: 'a', x: 0, y: 0 }]);
  assert.deepEqual(gr._held, { columns: [9], dir: 'LR' });
});
