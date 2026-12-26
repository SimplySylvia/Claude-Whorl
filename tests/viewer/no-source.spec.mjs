/** The map without any production data: every picture still opens, and nothing on it looks measured. */

import { expect, test } from '@playwright/test';
import { findings, graph, openMap, where } from './pages.mjs';

/** The sample's map without its numbers. */
const { runtime: _, integrations: __, playthroughs: ___, ...bare } = graph;

/** The sample map as it would be if nothing had been read from production. */
const UNMEASURED = {
  graph: {
    ...bare,
    app: { ...bare.app, name: 'Unmeasured' },
    nodes: bare.nodes.map(n => ({ ...n, source: undefined })),
    edges: bare.edges.filter(e => e.source !== 'trace'),
  },
  findings: { ...findings, findings: findings.findings.map(({ runtime, ...f }) => f) },
};

/** How a number from production is written. */
const MEASURED = /\bp95\b|\d ?ms\b|\d\/s\b|\d% err|seen in production|slowest trace/gi;

/** All the words that the code itself brings to the map, where a time such as `sleep 500 ms` may stand. */
const FROM_CODE = JSON.stringify([bare.nodes, bare.sources, bare.graphs, findings.findings.map(f => [f.title, f.why, f.triage])]);

/**
 * Find what looks measured on the page.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The numbers that the code doesn't have.
 */
async function measuredOn(page) {
  const said = await page.evaluate(() => ['#world', '#side'].map(at => document.querySelector(at)?.textContent ?? '').join(' '));
  return (said.match(MEASURED) ?? []).filter(one => !FROM_CODE.includes(one));
}

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('every picture opens without a source, and nothing on it looks measured', async ({ page }) => {
  const wrong = [];
  page.on('pageerror', error => wrong.push(error.message));
  const layers = new Set();
  for (const picture of UNMEASURED.graph.graphs) {
    await openMap(page, UNMEASURED, { hash: `#${picture.id}` });
    await expect.poll(async () => (await where(page)).cur).toBe(picture.id);
    await expect(page.locator('#world .n').first()).toBeVisible();
    await page.locator('#world .n').first().focus();
    await page.locator('#world .n').first().click();
    await expect.poll(async () => (await where(page)).selNode).toBeTruthy();
    expect(await measuredOn(page), picture.id).toEqual([]);
    layers.add(picture.layer);
  }
  expect([...layers].sort()).toEqual(['L0', 'L1', 'L2', 'L3']);
  expect(wrong).toEqual([]);
});

test('without a source, heat comes from the findings alone and says so', async ({ page }) => {
  await openMap(page, UNMEASURED);
  await page.keyboard.press('t');
  await expect(page.locator('#pHealth')).toContainText('score 0-100 from open findings');
  expect(await measuredOn(page)).toEqual([]);
  await page.keyboard.press('2');
  await expect(page.locator('.toast')).toContainText('This map has no production data');
});
