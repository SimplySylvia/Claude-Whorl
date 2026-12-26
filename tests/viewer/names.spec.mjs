/** The names that Claude gave: where they show, how they are told from the code's own, and how to hide them. */

import { expect, test } from '@playwright/test';
import { box, openMap } from './pages.mjs';

/** A shop with a list of two routes. The first has a name, and so does the function in it; the other's name is about older code. */
const REPO = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'routes', title: 'Web routes', layer: 'L0', kind: 'flows-index' },
      { id: 'flow-buy', title: 'POST /orders', layer: 'L1', kind: 'flow', seed: 'a.ts:1' },
      { id: 'flow-list', title: 'GET /orders', layer: 'L1', kind: 'flow', seed: 'a.ts:9' },
      { id: 'fn-pay', title: 'charge()', layer: 'L2', kind: 'function', file: 'a.ts', start_line: 1, end_line: 2 },
    ],
    nodes: [
      { id: 'routes#buy', kind: 'flow', label: 'POST /orders', sub: '1 step · a.ts:1', pos: { x: 0, y: 0 }, opens: ['flow-buy'] },
      { id: 'routes#list', kind: 'flow', label: 'GET /orders', sub: '0 steps · a.ts:9', pos: { x: 1, y: 0 }, opens: ['flow-list'] },
      {
        id: 'flow-buy#entry', kind: 'step', label: 'POST /orders', tags: ['entry'], pos: { x: 0, y: 0 },
        llm_label: 'Buy <everything> in the cart, and pay', llm_summary: 'Charges the card and keeps the order.',
      },
      { id: 'flow-buy#s1', kind: 'function', label: 'charge()', sub: 'a.ts:1', pos: { x: 1, y: 0 }, opens: ['fn-pay'] },
      { id: 'flow-buy#s2', kind: 'function', label: 'charge()', sub: 'if late · a.ts:1', pos: { x: 2, y: 0 }, opens: ['fn-pay'] },
      { id: 'flow-list#entry', kind: 'step', label: 'GET /orders', tags: ['entry'], pos: { x: 0, y: 0 }, llm_label: 'List orders', llm_old: true },
      { id: 'fn-pay#fn', kind: 'function', label: 'charge()', tags: ['entry'], pos: { x: 0, y: 0 }, llm_label: 'Charge the card' },
    ],
    edges: [{ from: 'flow-buy#entry', to: 'flow-buy#s1', kind: 'next', source: 'static' }],
    loops: [], machines: [], sources: { 'a.ts': { start_line: 1, lines: ['function charge() {', '}'] } },
  },
  findings: { schema_version: 1, graph_rev: '1', rules: {}, findings: [] },
};

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('a box has the name of what it opens, inside the box and marked as Claude\'s', async ({ page }) => {
  await openMap(page, REPO);
  const buy = box(page, 'buy');
  await expect(buy).toHaveAttribute('aria-label', /^POST \/orders, called Buy <everything> in the cart, and pay by Claude/);
  await expect(buy.locator('.said text')).toHaveText(/^Buy <.*…$/);
  const [frame, words] = await buy.locator('.said').evaluate(g => [...g.children].map(part => part.getBoundingClientRect().right));
  expect(words).toBeLessThan(frame);
  await buy.click();
  await expect(page.locator('#detail .claude')).toContainText('Charges the card and keeps the order.');
});

test('a name about older code is only in the details', async ({ page }) => {
  await openMap(page, REPO);
  await expect(box(page, 'list').locator('.said')).toHaveCount(0);
  await box(page, 'list').click();
  await expect(page.locator('#detail .claude')).toContainText('The code changed since Claude wrote this.');
});

test('a step that is only taken sometimes keeps saying when', async ({ page }) => {
  await openMap(page, { ...REPO, at: 'flow-buy' });
  await box(page, 's1').focus();
  await page.keyboard.press('Shift+Digit0');
  await expect(box(page, 's1')).toContainText('Charge the card');
  await expect(box(page, 's2').locator('.s')).toContainText('if late');
  await expect(box(page, 's2')).toHaveAttribute('aria-label', /called Charge the card by Claude, if late/);
});

test('search finds a name, and hiding Claude\'s text hides them all', async ({ page }) => {
  await openMap(page, REPO);
  await page.keyboard.press('Control+k');
  await page.locator('#q').fill('buy <every');
  await expect(page.locator('#results')).toContainText('POST /orders');
  await page.keyboard.press('Escape');
  await page.locator('#noai').check();
  await expect(page.locator('#world .said')).toHaveCount(0);
  await expect(box(page, 'buy')).not.toHaveAttribute('aria-label', /Claude/);
  await page.locator('#noai').uncheck();
  await expect(box(page, 'buy').locator('.said')).toHaveCount(1);
});

test('a name gives way when findings and health take up the box', async ({ page }) => {
  const finding = (id, severity) => ({
    id, rule: 'WH001', title: 'Loop', at: 'a.ts:1', status: 'open', confidence: 'high', reach: 'entry', base_severity: severity,
    stack: [{ graph: 'flow-buy', nodes: ['flow-buy#entry'] }], path: [{ node: 'flow-buy#entry', text: 'Here' }], why: ['a loop'], marks: [],
  });
  const findings = { ...REPO.findings, rules: { WH001: { title: 'Loop', limits: ['none'] } }, findings: ['high', 'high', 'med'].map((s, i) => finding(`wh-${i}`, s)) };
  await openMap(page, { ...REPO, findings });
  await page.keyboard.press('t');
  for (let i = 0; i < 4; i++) {
    await page.getByRole('button', { name: 'Zoom out' }).click();
    await page.waitForTimeout(250);
  }
  await expect(page.locator('#svg')).toHaveClass(/far/);
  await expect(box(page, 'buy').locator('.fc').first()).toBeAttached();
  await expect(box(page, 'buy').locator('.said')).toHaveCount(0);
});
