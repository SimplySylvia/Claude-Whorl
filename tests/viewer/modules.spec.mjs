/** The Modules lens on a repo's own map: short names, few enough of them, and circles of imports on a folder. */

import { expect, test } from '@playwright/test';
import { openMap } from './pages.mjs';

/** The modules of the boxes on the test map's function. */
const MANY = [
  'web/src/features/table/columns/', 'web/src/features/table/columns/utils/', 'web/src/features/table/cells/',
  'web/src/features/auth/server/lib/', 'web/src/features/billing/server/lib/', 'web/src/a/', 'web/src/b/', 'worker/', 'zod', 'react',
];

/** A repo whose folder has a circle of two boxes, and with two functions that call into a few modules and into many. */
const REPO = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'dir-src', title: 'src/', layer: 'L0', kind: 'folder' },
      { id: 'dir-calm', title: 'calm/', layer: 'L0', kind: 'folder' },
      { id: 'fn-few', title: 'few()', layer: 'L2', kind: 'function' },
      { id: 'fn-many', title: 'many()', layer: 'L2', kind: 'function' },
    ],
    nodes: [
      { id: 'dir-src#a', kind: 'folder', label: 'a/', module: 'a.ts circle · 3 files', opens: ['fn-few'], pos: { x: 0, y: 0 } },
      { id: 'dir-src#b', kind: 'folder', label: 'b/', module: 'a.ts circle · 3 files', opens: ['fn-many'], pos: { x: 1, y: 0 } },
      { id: 'dir-src#c', kind: 'folder', label: 'c/', opens: ['dir-calm'], pos: { x: 2, y: 0 } },
      { id: 'dir-calm#d', kind: 'file', label: 'd.ts', pos: { x: 0, y: 0 } },
      ...['api/', 'zod', ...MANY.slice(3, 5)].map((module, y) => ({ id: `fn-few#${y}`, kind: 'step', label: `f${y}`, module, pos: { x: 0, y } })),
      ...MANY.map((module, y) => ({ id: `fn-many#${y}`, kind: 'step', label: `m${y}`, module, pos: { x: 0, y } })),
    ],
    edges: [{ from: 'dir-src#a', to: 'dir-src#b', kind: 'call', source: 'static' }],
    loops: [], machines: [], sources: {},
  },
  findings: { schema_version: 1, graph_rev: '1', rules: {}, findings: [] },
};

/**
 * Read the names in the key.
 *
 * Parameters
 * ----------
 * page : Page
 *     The page.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The names, without the numbers behind them.
 */
const names = page => page.locator('#modkey .mkb').evaluateAll(all => all.map(b => b.childNodes[1].textContent));

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('a folder shows what imports each other in a circle', async ({ page }) => {
  await openMap(page, REPO, { hash: '#dir-src' });
  await page.locator('#bMod').click();
  await expect(page.locator('#modkey')).toContainText('Imports');
  await expect(page.locator('#modkey .mkb')).toHaveText('a.ts circle · 3 files2 here');
  await expect(page.locator('#world .mreg .mfill rect')).toHaveCount(2);
  await expect(page.locator('#toast')).toContainText('imports each other in a circle');
  await page.locator('#modkey .mkb').click();
  await expect(page.locator('#world .n.mout')).toHaveCount(1);
});

test('a folder with no circle says where modules show', async ({ page }) => {
  await openMap(page, REPO, { hash: '#dir-calm' });
  await page.locator('#bMod').click();
  await expect(page.locator('#modkey .mkb')).toHaveCount(0);
  await expect(page.locator('#toast')).toContainText('They show on flows, functions and loops');
});

test('a long path is cut to as many folders as tell it from the others', async ({ page }) => {
  await openMap(page, REPO, { hash: '#fn-few' });
  await page.locator('#bMod').click();
  expect(await names(page)).toEqual(['api/', '…/auth/server/lib/', '…/billing/server/lib/', 'zod']);
  await expect(page.locator('#modkey .mkb').nth(1)).toHaveAttribute('title', MANY[3]);
});

test('more than eight modules are put together by the folder they share', async ({ page }) => {
  await openMap(page, REPO, { hash: '#fn-many' });
  await page.locator('#bMod').click();
  expect(await names(page)).toEqual([
    'packages from outside', 'web/src/a/', 'web/src/b/', '…/auth/server/lib/', '…/billing/server/lib/', '…/table/cells/', '…/table/columns/', 'worker/',
  ]);
  await expect(page.locator('#modkey .mkb').first()).toContainText('2');
});
