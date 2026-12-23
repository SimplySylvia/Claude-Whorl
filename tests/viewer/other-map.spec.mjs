// A map that isn't the sample: the smallest app there can be, with none of Shopfront's data. Nothing of Shopfront shows.
import { expect, test } from '@playwright/test';
import { box, openMap, openViewer, where } from './pages.mjs';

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

test('every view, panel and menu works, and none mentions the sample', async ({ page }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await openMap(page, TINY);
  const text = [];
  const read = async () => text.push(await page.evaluate(() => document.getElementById('app').innerText + document.getElementById('dlg').innerText));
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
  expect(text.join('\n').match(/.*(shopfront|payment|stripe|retry-payments|611|risk-svc).*/gi)).toBeNull();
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
