/** The viewer on a repo's own map, which starts with its folders and files. */

import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/** The lines of the one file that has code: a function at line 2, and a loop near the end of it. */
const LINES = ['// orders', 'export function send() {', ...Array(60).fill('  step()'), '  while (true) { fetch(url) }', '}', '// end'];

/** A small repo: a folder and a file on the front page, and a file with a function that holds a loop. */
const REPO = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'dir-top', title: 'shop', layer: 'L0', kind: 'folder', note: '3 files with no functions not drawn' },
      { id: 'dir-lib', title: 'lib/', layer: 'L0', kind: 'folder', file: 'lib/' },
      { id: 'file-orders', title: 'orders.ts', layer: 'L1', kind: 'file', file: 'lib/orders.ts', start_line: 1 },
      { id: 'fn-send', title: 'send()', layer: 'L2', kind: 'function', file: 'lib/orders.ts', start_line: 2, end_line: 64 },
      { id: 'lp-a', title: 'while (true)', layer: 'L3', kind: 'loop', file: 'lib/orders.ts', start_line: 63, code_of: 'fn-send' },
    ],
    nodes: [
      { id: 'dir-top#lib/', kind: 'folder', label: 'lib/', sub: '1 file · 1 fn', file: 'lib/', pos: { x: 1, y: 0 }, opens: ['dir-lib'] },
      { id: 'dir-top#start.ts', kind: 'file', label: 'start.ts', sub: '1 function', pos: { x: 0, y: 0 } },
      { id: 'dir-lib#orders.ts', kind: 'file', label: 'orders.ts', pos: { x: 0, y: 0 }, opens: ['file-orders'] },
      { id: 'file-orders#send()', kind: 'function', label: 'send()', sub: 'L2–64', lines: [2], pos: { x: 0, y: 0 }, opens: ['fn-send'] },
      { id: 'fn-send#fn', kind: 'function', label: 'send()', lines: [2], pos: { x: 0, y: 0 } },
      { id: 'fn-send#loop', kind: 'loop-head', label: 'while (true)', lines: [63], pos: { x: 1, y: 0 }, opens: ['lp-a'] },
      { id: 'lp-a#head', kind: 'loop-head', label: 'while (true)', lines: [63], pos: { x: 0, y: 0 } },
    ],
    edges: [
      { from: 'dir-top#start.ts', to: 'dir-top#lib/', kind: 'call', source: 'static', count: 12 },
      { from: 'fn-send#fn', to: 'fn-send#loop', kind: 'next', source: 'static' },
    ],
    loops: [], machines: [], sources: { 'lib/orders.ts': { start_line: 1, lines: LINES } },
  },
  findings: {
    schema_version: 1, graph_rev: '1', rules: { WH001: { title: 'Loop with no way out', limits: ['It may be meant.'] } },
    findings: [{
      id: 'wh-1', rule: 'WH001', title: 'Loop with no way out', at: 'lib/orders.ts:63', loop: 'a', status: 'open',
      base_severity: 'high', confidence: 'high', reach: 'entry', is_new: false,
      stack: [{ graph: 'fn-send', nodes: ['fn-send#loop'] }, { graph: 'lp-a', nodes: ['lp-a#head'] }],
      path: [{ node: 'lp-a#head', text: 'It goes round.' }], why: ['Nothing leaves it.'],
      marks: [{ kind: 'cause', file: 'lib/orders.ts', line: 63, step: 1 }],
    }],
  },
};

/** The buttons at the top right that only make sense when the map has a branch. */
const COMPARE = '#bDiff, #banner';

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('it starts at the front page, and a box leads down to the loop', async ({ page }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await openMap(page, REPO);
  for (const [picture, next] of [['dir-top', 'lib/'], ['dir-lib', 'orders.ts'], ['file-orders', 'send()'], ['fn-send', 'loop']]) {
    expect((await where(page)).cur).toBe(picture);
    await box(page, next).focus();
    await page.keyboard.press('Enter');
    // The page puts the focus on the new picture's first box a moment later, which would undo the next turn's focus.
    await expect(page.locator('#world .n[tabindex="0"]')).toBeFocused();
  }
  await expect.poll(async () => (await where(page)).cur).toBe('lp-a');
  await expect(page.locator('#levels')).toHaveText('FolderFileFunctionLoop');
  await expect(page.locator('#crumbs')).toContainText('shop');
  expect(errors).toEqual([]);
});

test('it says what is not drawn, and how many calls a wire stands for', async ({ page }) => {
  await openMap(page, REPO);
  await expect(page.locator('#tag')).toContainText('3 files with no functions not drawn');
  await expect(page.locator('#world .e [data-tip], #world g[data-tip*="start.ts → lib/"]').first()).toHaveAttribute('data-tip', /12 calls in the code/);
});

test('with no branch to compare, nothing offers to compare it', async ({ page }) => {
  await openMap(page, REPO);
  for (const part of await page.locator(COMPARE).all()) await expect(part).toBeHidden();
  await expect(page.locator('#ftabs')).not.toContainText('New on branch');
});

test('the menu beside the name lists the folders', async ({ page }) => {
  await openMap(page, REPO);
  await page.locator('#crumbs [data-sys]').click();
  await expect(page.locator('#ctx')).toContainText('Go to a folder');
  await page.locator('#ctx [role=menuitem]', { hasText: 'lib/' }).click();
  await expect.poll(async () => (await where(page)).cur).toBe('dir-lib');
});

test('the code tab shows a whole file, and only the lines of a function', async ({ page }) => {
  await openMap(page, { ...REPO, at: 'file-orders' });
  await page.locator('[data-itab=code]').click();
  await expect(page.locator('#codep')).toContainText('// orders');
  await expect(page.locator('#codep')).toContainText('// end');
  await box(page, 'send()').focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('#codep')).not.toContainText('// orders');
  await expect(page.locator('#codep')).toContainText('while (true)');
  await expect(page.locator('#codep')).not.toContainText('// end');
});

test('the code tab scrolls to the line that causes the finding', async ({ page }) => {
  await openMap(page, { ...REPO, at: 'wh-1' });
  await page.locator('[data-itab=code]').click();
  await expect(page.locator('#codep .ln.tr-high').first()).toBeInViewport();
});
