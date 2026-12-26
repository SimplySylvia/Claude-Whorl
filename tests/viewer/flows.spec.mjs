/** The viewer on a map with flows: the lists that lead to them, and a function that many of them run. */

import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/** The numbers of the flows. */
const FLOWS = [...Array(8).keys()];

/** A small repo with eight web routes that all run the same function. */
const REPO = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'dir-top', title: 'shop', layer: 'L0', kind: 'folder' },
      { id: 'routes', title: 'Web routes', layer: 'L0', kind: 'flows-index' },
      ...FLOWS.map(i => ({ id: `flow-${i}`, title: `GET /r${i}`, layer: 'L1', kind: 'flow', seed: `app.ts:${i + 1}` })),
      { id: 'fn-send', title: 'send()', layer: 'L2', kind: 'function' },
    ],
    nodes: [
      { id: 'dir-top#routes', kind: 'flow', label: 'Web routes', sub: '8 routes', pos: { x: 0, y: 0 }, opens: ['routes'] },
      ...FLOWS.flatMap(i => [
        { id: `routes#r${i}`, kind: 'flow', label: `GET /r${i}`, pos: { x: i, y: 0 }, opens: [`flow-${i}`] },
        { id: `flow-${i}#entry`, kind: 'step', label: `GET /r${i}`, tags: ['entry'], pos: { x: 0, y: 0 } },
        { id: `flow-${i}#send`, kind: 'function', label: 'send()', pos: { x: 1, y: 0 }, opens: ['fn-send'] },
      ]),
      { id: 'fn-send#fn', kind: 'function', label: 'send()', pos: { x: 0, y: 0 } },
    ],
    edges: FLOWS.map(i => ({ from: `flow-${i}#entry`, to: `flow-${i}#send`, kind: 'next', source: 'static' })),
    loops: [], machines: [], sources: {},
  },
  findings: { schema_version: 1, graph_rev: '1', rules: {}, findings: [] },
};

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('the front page leads to a flow, and from there to a function that says which flows run it', async ({ page }) => {
  await openMap(page, REPO);
  for (const [picture, next, name] of [['dir-top', 'routes', 'Folder'], ['routes', 'r7', 'Flows'], ['flow-7', 'send', 'Flow']]) {
    expect((await where(page)).cur).toBe(picture);
    await expect(page.locator('#crumbs')).toContainText(name);
    await box(page, next).focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('#world .n[tabindex="0"]')).toBeFocused();
  }
  await expect.poll(async () => (await where(page)).cur).toBe('fn-send');
  const shared = page.locator('#tag [data-from]');
  // The first six, and the one that led here.
  await expect(shared).toHaveText(['GET /r0', 'GET /r1', 'GET /r2', 'GET /r3', 'GET /r4', 'GET /r5', 'GET /r7']);
  await expect(page.locator('#tag [aria-pressed="true"]')).toHaveText('GET /r7');
  await expect(page.locator('#tag')).toContainText('shared by 8:');
  await expect(page.locator('#tag')).toContainText('and 1 more');
});

test('a long way down stays clear of the buttons on the right', async ({ page }) => {
  const long = structuredClone(REPO);
  for (const g of long.graph.graphs) if (g.kind === 'flow') g.title = `GET /${'a-long-path/'.repeat(12)}${g.id}`;
  await openMap(page, long);
  await box(page, 'routes').focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('#world .n[tabindex="0"]')).toBeFocused();
  await box(page, 'r0').focus();
  await page.keyboard.press('Enter');
  await expect.poll(async () => (await where(page)).cur).toBe('flow-0');
  const gap = () => page.evaluate(() => document.getElementById('tr').getBoundingClientRect().left - document.getElementById('tl').getBoundingClientRect().right);
  await expect.poll(gap).toBeGreaterThan(0);
  await page.evaluate(() => { document.getElementById('bDD').textContent = 'A much longer name of a source'; });
  await expect.poll(gap).toBeGreaterThan(0);
});

test('a request with no traces plays from the code alone, also from a function it was opened from', async ({ page }) => {
  await openMap(page, REPO);
  await page.keyboard.press('p');
  await expect(page.locator('.toast')).toHaveText('Open a request or a job first, then play it.');
  for (const next of ['routes', 'r2', 'send']) {
    await box(page, next).focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('#world .n[tabindex="0"]')).toBeFocused();
  }
  await expect.poll(async () => (await where(page)).cur).toBe('fn-send');
  await page.keyboard.press('p');
  await expect.poll(async () => (await where(page)).cur).toBe('flow-2');
  await expect(page.locator('#pTxt')).toHaveText('GET /r2 comes in.');
  await expect(page.locator('#pSel')).toHaveText('GET /r2 · from the code');
  await expect(page.locator('#pTime')).toBeEmpty();
  await expect(page.locator('#pSrc')).toContainText('From the code alone');
  await page.keyboard.press('ArrowRight');
  await expect(page.locator('#pTxt')).toHaveText('send()');
});
