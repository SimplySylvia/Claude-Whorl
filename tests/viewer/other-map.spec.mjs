/** The viewer works on a map that isn't the sample. */

import { expect, test } from '@playwright/test';
import { box, openMap, openViewer, where } from './pages.mjs';

/** The smallest map worth drawing, with one finding. */
const TINY = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'Tiny' },
    graphs: [
      { id: 'system', title: 'Tiny', layer: 'L0', kind: 'system' },
      { id: 'lp-a', title: 'while (true)', layer: 'L3', kind: 'loop' },
    ],
    nodes: [
      { id: 'system#web', kind: 'service', label: 'Web', pos: { x: 0, y: 0 }, opens: ['lp-a'] },
      { id: 'lp-a#head', kind: 'loop-head', label: 'while (true)', pos: { x: 0, y: 0 }, lines: [2] },
      { id: 'lp-a#body', kind: 'block', label: 'sleep(500)', pos: { x: 1, y: 0 }, lines: [3], tags: ['wait'] },
    ],
    edges: [
      { from: 'lp-a#head', to: 'lp-a#body', kind: 'next', source: 'static' },
      { from: 'lp-a#body', to: 'lp-a#head', kind: 'back', source: 'static' },
    ],
    loops: [], machines: [], sources: {},
  },
  findings: { schema_version: 1, graph_rev: '1', rules: {}, findings: [] },
};

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('with no production data, the page says so', async ({ page }) => {
  await openMap(page, TINY);
  await expect(page.locator('#bDD')).toHaveText('No production data');
  await page.keyboard.press('2');
  await expect(page.locator('.toast')).toContainText('This map has no production data');
});

test('a picture is laid out when it is first shown, so a map with thousands of them opens at once', async ({ page }) => {
  await openMap(page, TINY);
  const laidOut = () => page.evaluate(() => Object.keys(window.__whorl.G).filter(id => window.__whorl.G[id]._lay));
  expect(await laidOut()).toEqual(['system']);
  await box(page, 'web').focus();
  await page.keyboard.press('Enter');
  await expect.poll(laidOut).toEqual(['system', 'lp-a']);
});

test('every view, panel and menu works, and none mentions the sample', async ({ page }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await openMap(page, TINY);
  const text = [];
  const read = async () => text.push(await page.evaluate(() => document.getElementById('app').innerText + document.getElementById('dlg').innerText));
  await page.keyboard.press('/');
  for (const word of ['play through', 'datadog', 'sample']) {
    await page.locator('#q').fill(word);
    await read();
  }
  await page.locator('#q').fill('');
  await page.keyboard.press('Escape');
  await expect(page.locator('#pal')).toBeHidden();
  for (const key of ['2', '3', '4', '1', 'p', 't', 't', 'f', 'f', '`', '?', 'Escape', '/', 'Escape', 'w', 'w']) {
    await page.keyboard.press(key);
    await page.waitForTimeout(60);
    await read();
  }
  for (const id of ['bDD', 'dlgx', 'bMod', 'bTitle', 'bMenu']) {
    await page.evaluate(i => document.getElementById(i).click(), id);
    await read();
  }
  for (const tab of ['code', 'health', 'stack', 'find']) {
    await page.evaluate(t => document.querySelector(`[data-itab=${t}]`).click(), tab);
    await read();
  }
  await page.evaluate(() => { document.getElementById('appm').hidden = true; });
  await box(page, 'web').dblclick();
  await expect.poll(async () => (await where(page)).cur).toBe('lp-a');
  await read();
  expect(errors).toEqual([]);
  expect(text.join('\n').match(/.*(shopfront|payment|stripe|retry-payments|611|risk-svc|sample data|env:prod|card declined).*/gi)).toBeNull();
});

for (const [at, state] of [
  ['f-checkout', { cur: 'f-checkout' }],
  ['f-checkout#charge', { cur: 'f-checkout', selNode: 'charge' }],
  ['wh-7f3a', { cur: 'lp-charge', sel: 'wh-7f3a', drill: true }],
  ['gone', { cur: 'system' }],
]) {
  test(`opened at ${at}, it starts there`, async ({ page }) => {
    await openViewer(page, { at });
    expect(await where(page)).toMatchObject(state);
  });
}

/** A map with one status on its States view, which the code sets in one place. */
const STATUS = structuredClone(TINY);
STATUS.graph.graphs.push(
  { id: 'fn-pay', title: 'pay()', layer: 'L2', kind: 'function' },
  { id: 'sm-index', title: 'State machines', layer: 'L0', kind: 'states-index', seed: '1 state machine (score 5 or more)' },
);
STATUS.graph.nodes.push(
  { id: 'fn-pay#fn', kind: 'function', label: 'pay()', pos: { x: 0, y: 0 }, lines: [3] },
  {
    id: 'sm-index#order', kind: 'state', label: 'Order.status', sub: 'field · 2 names · score 6', pos: { x: 0, y: 0 },
    candidate: {
      score: 6, why: 'a type with 2 names +3', at: 'src/order.ts:1', states: ['new', 'paid'],
      uses: [
        { at: 'src/order.ts:4', does: 'sets', state: 'paid', node: 'fn-pay#fn' },
        { at: 'src/mail.ts:9', does: 'compares', state: 'paid' },
      ],
    },
  },
);

test('a status on the States view says what its score is made of, and opens the code that sets it', async ({ page }) => {
  await openMap(page, STATUS);
  await page.keyboard.press('4');
  await expect.poll(() => where(page)).toMatchObject({ cur: 'sm-index' });
  await box(page, 'order').click();
  const panel = page.locator('#pFind');
  await expect(panel).toContainText('Candidate score 6 · machine');
  await expect(panel).toContainText('a type with 2 names +3');
  await expect(panel).toContainText('Compared in (1)');
  await expect(panel).toContainText('src/mail.ts:9');
  await panel.getByRole('button', { name: 'line 4' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'fn-pay', selNode: 'fn' });
});

test('a status that Stripe keeps says so, and where the code asks for it', async ({ page }) => {
  const kept = structuredClone(STATUS), row = kept.graph.nodes.at(-1);
  row.label = 'Stripe Subscription';
  row.candidate = {
    vendor: { name: 'Stripe', told: 'docs.stripe.com/billing/subscriptions/overview' }, states: ['active', 'past_due'],
    uses: [{ at: 'src/order.ts:4', does: 'compares', state: 'past_due', node: 'fn-pay#fn' }],
  };
  await openMap(page, kept);
  await page.keyboard.press('4');
  await box(page, 'order').click();
  const panel = page.locator('#pFind');
  await expect(panel).toContainText('Kept by Stripe');
  await expect(panel).toContainText('Asked for in (1)');
  await expect(panel).not.toContainText('Candidate score');
  await panel.getByRole('button', { name: 'src/order.ts:4' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'fn-pay', selNode: 'fn' });
});

/** A map with two tables on its Data view, one of which the code changes in one place. */
const TABLES = structuredClone(TINY);
TABLES.graph.graphs.push(
  { id: 'fn-pay', title: 'pay()', layer: 'L2', kind: 'function' },
  { id: 'db-map', title: 'Database', layer: 'L0', kind: 'data', seed: 'the Prisma schema and the queries in the code' },
  { id: 'tb-Order', title: 'Order', layer: 'L1', kind: 'data', note: 'left: what changes it' },
);
TABLES.graph.nodes.push(
  { id: 'fn-pay#fn', kind: 'function', label: 'pay()', pos: { x: 0, y: 0 }, lines: [3] },
  { id: 'fn-pay#save', kind: 'step', label: 'prisma.order.update', pos: { x: 1, y: 0 }, lines: [4], tags: ['io'] },
  {
    id: 'db-map#Order', kind: 'table', label: 'Order', sub: '2 columns · 1 query', pos: { x: 0, y: 0 }, opens: ['tb-Order'],
    table: {
      stored: 'orders', columns: ['id String', 'userId String'], indexes: ['primary key (id)'],
      uses: [{ at: 'src/order.ts:4', does: 'update', writes: true, node: 'fn-pay#save' }],
    },
  },
  { id: 'db-map#User', kind: 'table', label: 'User', sub: 'no query found', pos: { x: 1, y: 0 }, table: { columns: [], indexes: [], uses: [] } },
  { id: 'tb-Order#pay()', kind: 'function', label: 'pay()', pos: { x: 0, y: 0 }, same_as: 'fn-pay#fn' },
  { id: 'tb-Order#Order', kind: 'table', label: 'Order', pos: { x: 1, y: 0 } },
);
TABLES.graph.edges.push(
  { from: 'db-map#Order', to: 'db-map#User', kind: 'refers', source: 'static', count: 1 },
  { from: 'tb-Order#pay()', to: 'tb-Order#Order', kind: 'writes', source: 'static', label: 'update', count: 1 },
);

test('a table on the Data view says what is in it and what changes it, and the code leads back to it', async ({ page }) => {
  await openMap(page, TABLES);
  await page.keyboard.press('3');
  await expect.poll(() => where(page)).toMatchObject({ cur: 'db-map' });
  const panel = page.locator('#pFind');
  await box(page, 'User').click();
  await expect(panel).toContainText('No query for it was found in the code');
  await box(page, 'Order').click();
  for (const said of ['Called orders in the database', 'id String · userId String', 'primary key (id)', 'Changed in (1)']) await expect(panel).toContainText(said);
  await expect(panel).not.toContainText('Read in');
  await panel.getByRole('button', { name: 'order.ts:4' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'fn-pay', selNode: 'save' });
  await panel.getByRole('button', { name: 'open the data map' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'db-map', selNode: 'Order' });
  await page.keyboard.press('Enter');
  await expect.poll(() => where(page)).toMatchObject({ cur: 'tb-Order' });
  await box(page, 'Order').click();
  await expect(panel).toContainText('id String · userId String');
});

test('what a database says about a table is shown with what the code says', async ({ page }) => {
  const map = structuredClone(TABLES);
  map.graph.runtime = {
    source: 'PostgreSQL', window: 'since 2026-01-01', db_source: 'PostgreSQL 16.4 · since 2026-01-01',
    db_schema: [{ table: 'db-map#Order', columns: ['id text'], indexes: ['primary key (id), used never'], note: 'About 1,200 rows.' }],
    db_queries: [
      { from: 'fn-pay#save', to: 'db-map#Order', sql: 'UPDATE orders', calls: '4 times', mean_ms: 12, slowest_ms: 40, plan: 'goes through orders without an index' },
      { to: 'db-map#Order', sql: 'SELECT ? FROM orders', calls: 'once', mean_ms: 2, slowest_ms: 2 },
      { to: 'db-map#Order', sql: 'DELETE FROM orders', calls: 'once', mean_ms: 3, slowest_ms: 3 },
    ],
  };
  await openMap(page, map);
  await page.keyboard.press('2');
  await expect(page.locator('.toast')).toContainText('PostgreSQL says nothing about requests and jobs');
  await page.keyboard.press('3');
  await box(page, 'Order').click();
  const panel = page.locator('#pFind');
  for (const said of [
    'About 1,200 rows.', 'primary key (id), used never', 'Queries (3)', 'PostgreSQL 16.4 · since 2026-01-01', 'DELETE FROM orders', 'Changed in (1)',
    '4 times · 12 ms on average · 40 ms at most · goes through orders without an index',
  ]) await expect(panel).toContainText(said);
  await panel.getByRole('button', { name: 'Show in the code' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'fn-pay', selNode: 'save' });
});

test("Claude's explanation shows quoted code as code, and names the boxes it is based on", async ({ page }) => {
  const map = structuredClone(TINY);
  map.graph.sources = { 'src/poll.ts': { start_line: 1, lines: ['function poll() {', '  while (true) {', '    sleep(500)', '  }', '}'] } };
  map.findings.rules = { WH001: { title: 'Loop that never ends', limits: ['It may be meant.'] } };
  map.findings.findings = [{
    id: 'wh-1', rule: 'WH001', title: 'Loop that never ends', at: 'src/poll.ts:2', loop: 'lp-a', stack: [{ graph: 'lp-a', nodes: ['lp-a#head'] }],
    path: [{ node: 'lp-a#head', text: 'while (true): nothing leaves it' }], why: ['No way out.'], confidence: 'high', reach: 'entry', base_severity: 'med',
    severity: 'med', status: 'open', is_new: false, marks: [{ file: 'src/poll.ts', line: 2, kind: 'cause', note: 'no way out' }],
    triage: { agent: 'auditor', explanation: 'It waits in `sleep(500)` <b>forever</b>.', cites: ['lp-a#body'] },
  }];
  await openMap(page, map);
  await page.locator('[data-f="wh-1"]').first().click();
  const card = page.locator('.claude');
  await expect(card.locator('code')).toHaveText('sleep(500)');
  await expect(card).toContainText('<b>forever</b>');
  await card.getByRole('button', { name: 'sleep(500)' }).click();
  await expect.poll(() => where(page)).toMatchObject({ cur: 'lp-a', selNode: 'body' });
});

/**
 * Give the small map a finding, ``wh-1``.
 *
 * Returns
 * -------
 * Object
 *     The map, which may be changed.
 */
function withFinding() {
  const map = structuredClone(TINY);
  map.findings.rules = { WH001: { title: 'Loop that never ends', limits: ['It may be meant.'] } };
  map.findings.findings = [{
    id: 'wh-1', rule: 'WH001', title: 'Loop that never ends', at: 'src/poll.ts:2', loop: 'lp-a', stack: [{ graph: 'lp-a', nodes: ['lp-a#head'] }],
    path: [{ node: 'lp-a#head', text: 'nothing leaves it' }], why: ['No way out.'], confidence: 'high', reach: 'entry', base_severity: 'med',
    severity: 'med', status: 'open', is_new: false, marks: [{ file: 'src/poll.ts', line: 2, kind: 'cause', note: 'no way out' }],
  }];
  return map;
}

test('dismissing a finding on a repo of your own gives the line that keeps it', async ({ page }) => {
  await page.addInitScript(() => {
    const value = { writeText: async text => { window.copied = text; } };
    Object.defineProperty(navigator, 'clipboard', { value });
  });
  const map = withFinding();
  await openMap(page, map);
  const copied = () => page.evaluate(() => window.copied);
  await page.locator('[data-f="wh-1"]').first().click();
  await page.getByRole('button', { name: 'Dismiss…' }).click();
  await page.getByLabel('Intended').check();
  await page.getByLabel('Note').fill('a worker');
  await page.getByRole('button', { name: 'Dismiss', exact: true }).click();
  await expect(page.locator('#toast')).toContainText('Paste it into Claude Code');
  expect(await copied()).toBe('Using whorl, dismiss finding wh-1. Reason: Intended. Note: a worker');
  await page.getByRole('button', { name: 'Restore' }).click();
  await expect.poll(copied).toBe('Using whorl, restore finding wh-1: it should no longer be dismissed.');
});

test('numbers without a latency budget are shown, and nothing says there is one', async ({ page }) => {
  const runtime = {
    source: 'OpenTelemetry', window: '24 h', edges: [],
    metrics: [{ node: 'system#web', p95_ms: 22, calls_per_s: 4, error_pct: 0 }],
  };
  await openMap(page, { ...TINY, graph: { ...TINY.graph, runtime } });
  await page.keyboard.press('2');
  await expect(page.locator('.toast')).toHaveText('Runtime from OpenTelemetry · 24 h.');
  await expect(box(page, 'web')).toContainText('22 ms');
  await page.keyboard.press('t');
  await expect(page.locator('#pHealth')).toContainText('score 0-100 from error rate and open findings');
  await expect(page.locator('#pHealth')).toContainText('Hardly any errors, no open findings');
  await expect(page.locator('#pHealth')).not.toContainText('budget');
});

test('the slowest trace is shown with the boxes it went through, and a step leads to its box', async ({ page }) => {
  const step = (name, more) => ({ service: 'web', name, start_ms: 0, duration_ms: 10, error: false, depth: 0, ...more });
  const runtime = {
    source: 'OpenTelemetry', window: '24 h', edges: [],
    metrics: [{ node: 'system#web', p95_ms: 22, calls_per_s: 4, error_pct: 0, trace: 'lp-a' }],
    traces: [
      { id: 'one', graph: 'other', title: 'Another', when: 'today', total_ms: 90, spans: [step('elsewhere')] },
      { id: '', graph: 'lp-a', title: 'GET /', when: 'today', total_ms: 40, spans: [step('GET /'), step('sleep', { node: 'lp-a#body', times: 3, depth: 1 })] },
    ],
  };
  await openMap(page, { ...TINY, graph: { ...TINY.graph, runtime } });
  await box(page, 'web').click();
  await page.getByText('Slowest trace through this box').click();
  await expect(page.locator('.wf')).toContainText('GET /');
  await expect(page.locator('.wf')).not.toContainText('elsewhere');
  await expect(page.locator('.wf button.wfr')).toHaveCount(1);
  await page.locator('.wf button.wfr', { hasText: '3× sleep' }).click();
  await expect.poll(() => where(page)).toMatchObject({ selNode: 'body' });
});

test('a box that leads to a request over its budget is hot, and names it', async ({ page }) => {
  const over = { graph: 'lp-a', p95_ms: 800, budget_ms: 200 };
  const runtime = {
    source: 'OpenTelemetry', window: '24 h', edges: [],
    metrics: [{ node: 'system#web', p95_ms: 22, calls_per_s: 4, error_pct: 0, over }],
  };
  await openMap(page, { ...TINY, graph: { ...TINY.graph, runtime } });
  await page.keyboard.press('2');
  await box(page, 'web').click();
  await expect(page.locator('.rtcard')).toContainText('Over budget: while (true), p95 800 ms · budget 200 ms');
  await page.keyboard.press('t');
  await expect(page.locator('#pHealth')).toContainText('while (true): p95 800 ms, 4× its 200 ms budget');
  await expect(page.locator('#pHealth')).toContainText('score 0-100 from p95 against budget, error rate and open findings');
});

test('a finding shows what production says about it, with the trace it was seen in', async ({ page }) => {
  const step = (name, more) => ({ service: 'web', name, start_ms: 0, duration_ms: 10, error: false, depth: 0, ...more });
  const runtime = {
    source: 'OpenTelemetry', window: '24 h', edges: [], metrics: [],
    traces: [{ id: '', graph: 'lp-a', title: 'GET /', when: 'today', total_ms: 40, spans: [step('GET /'), step('sleep', { node: 'lp-a#body', times: 3, depth: 1 })] }],
    evidence: [{ finding: 'wh-1', says: ['In the slowest GET /, sleep ran 3 times.'], seen: true, trace: 'lp-a', step: 'lp-a#body' }],
  };
  const map = withFinding();
  await openMap(page, { ...map, graph: { ...map.graph, runtime } });
  await page.locator('[data-f="wh-1"]').first().click();
  await expect(page.locator('.rtev')).toContainText('seen in production');
  await expect(page.locator('.rtev')).toContainText('sleep ran 3 times');
  await expect(page.locator('.rtev .wfr.here')).toHaveText(/3× sleep/);
  await expect(page.locator('.rtev [data-play]')).toHaveCount(0);
  await expect(page.locator('#detail .claude')).toHaveCount(0); // nothing explained it yet
});

test('the slowest trace of a repo of your own plays from the box it is shown with', async ({ page }) => {
  const step = (name, more) => ({ service: 'web', name, start_ms: 0, duration_ms: 10, error: false, depth: 0, ...more });
  const runtime = {
    source: 'OpenTelemetry', window: '24 h', edges: [], metrics: [{ node: 'system#web', p95_ms: 22, calls_per_s: 4, error_pct: 0, trace: 'lp-a' }],
    traces: [{ id: '', graph: 'lp-a', title: 'GET /', when: 'today', total_ms: 40, spans: [step('GET /', { node: 'lp-a#head' })] }],
  };
  const steps = [{ node: 'lp-a#head', at_ms: 0, text: 'web: GET / takes 40 ms in all.' }, { node: 'lp-a#body', from: 'lp-a#head', at_ms: 9, text: 'Done.' }];
  const playthroughs = [{ id: 'lp-a', title: 'GET /', source: 'The slowest time in 24 h', starts_for: ['lp-a'], steps }];
  await openMap(page, { ...TINY, graph: { ...TINY.graph, runtime, playthroughs } });
  await box(page, 'web').click();
  await page.getByRole('button', { name: '▶ Play through' }).click();
  await expect(page.locator('#pTxt')).toHaveText('web: GET / takes 40 ms in all.');
  await expect(page.locator('#pSel')).toHaveText('GET /');
  await expect.poll(() => where(page)).toMatchObject({ cur: 'lp-a' });
  await page.getByRole('button', { name: 'Next step' }).click();
  await expect(page.locator('#pStep')).toHaveText('2 / 2');
});
