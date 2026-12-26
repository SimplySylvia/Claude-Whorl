/** Going back to old commits and coming back, with no box out of place. */

import zlib from 'node:zlib';
import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/** The commits, newest first. The map of the second is the one of the first, which changed no code. */
const STOPS = [
  { title: 'Words', files: 0, lines: 0 },
  { title: 'Send mail', files: 2, lines: 40, came: { high: 1 }, went: {}, moved: { 'fn-send': 'fn-post' }, same: true },
  { title: 'Start with orders', files: 1, lines: 3 },
].map((stop, i) => ({ ...stop, id: `${3 - i}`.repeat(40), at: 1.7e9 - i * 86400 }));

/**
 * Make a picture.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The picture.
 * boxes : Array<Array>
 *     The id, kind, column, row and, to open one, picture of each box.
 *
 * Returns
 * -------
 * Object
 *     `graph`, `nodes` and `edges`.
 */
const picture = (graph, boxes) => ({
  graph,
  nodes: boxes.map(([id, kind, x, y, opens]) => ({ id: `${graph.id}#${id}`, kind, label: id, pos: { x, y }, ...(graph.start_line && { lines: [1] }), ...(opens && { opens: [opens] }) })),
  edges: [],
});

/** The front page's own part, and those of the pictures of code. */
const DIR = { id: 'dir', title: 'shop', layer: 'L0', kind: 'folder' },
  FILE = { id: 'file-o', title: 'orders.ts', layer: 'L1', kind: 'file', file: 'orders.ts', start_line: 1 },
  CODE = { layer: 'L2', kind: 'function', file: 'orders.ts', start_line: 1, end_line: 3 };

/** The map of today: `mail.ts` is new, and `post()` is called `send()`. */
const NEW = [
  picture(DIR, [['mail.ts', 'file', 0, 0, 'file-m'], ['orders.ts', 'file', 0, 1, 'file-o'], ['db.ts', 'file', 1, 1]]),
  picture(FILE, [['send()', 'function', 0, 0, 'fn-send']]),
  picture({ ...FILE, id: 'file-m', title: 'mail.ts', file: 'mail.ts' }, [['mail()', 'function', 0, 0]]),
  picture({ ...CODE, id: 'fn-send', title: 'send()' }, [['fn', 'function', 0, 0]]),
];

/** The pictures that differ on the oldest map. The engine puts `orders.ts` in the first row there. */
const OLD = [
  picture(DIR, [['orders.ts', 'file', 0, 0, 'file-o'], ['db.ts', 'file', 1, 0]]),
  picture(FILE, [['post()', 'function', 0, 0, 'fn-post']]),
  picture({ ...CODE, id: 'fn-post', title: 'post()' }, [['fn', 'function', 0, 0]]),
];

/** The code of today and of then. */
const LINES = [['function send() {', '  mail()', '}'], ['function post() {', '  save()', '}']];

/** What is on every map beside its pictures. */
const REST = { schema_version: 1, graph_rev: '1', app: { name: 'shop' }, machines: [] };

/**
 * Write a script of `.whorl/history/`.
 *
 * Parameters
 * ----------
 * name : string
 *     What it sets on the page's window.
 * value : Object
 *     What it holds.
 *
 * Returns
 * -------
 * string
 *     The script.
 */
const packed = (name, value) => `(window.WHORL_BACK??={});window.${name}="${zlib.deflateSync(JSON.stringify(value)).toString('base64')}"`;

/** The step from today to the oldest map. */
const STEP = {
  rest: REST, pictures: OLD, order: [[0, 4, ['dir', 'file-o', 'fn-post']]], lines: { 'orders.ts': [[0, 3, LINES[1]]] }, files: [[0, 1, []]], findings: [], found: [],
};

/** The step from the oldest map to the one of today. */
const FORTH = {
  rest: REST, pictures: NEW, order: [[0, 3, NEW.map(p => p.graph.id)]], lines: { 'orders.ts': [[0, 3, LINES[0]]], 'mail.ts': [[0, 0, ['mail']]] }, files: [[0, 0, ['mail.ts']]], findings: [], found: [],
};

/**
 * Open the page.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * o : Object, optional
 *     `edited`, whether the newest map has edits that aren't committed, `start`, how far the history is, `older`, how many commits there
 *     are before the oldest, five in nine with the same code and the others going from one of the two maps to the other, and what
 *     `openMap` takes. `first` is how many of `STOPS` there are.
 *
 * Returns
 * -------
 * Promise<Object>
 *     The scripts beside the page.
 */
async function open(page, { edited, start = 'first', older = 0, first = STOPS.length, ...options } = {}) {
  const sources = { 'mail.ts': { start_line: 1, lines: ['mail'] }, 'orders.ts': { start_line: 1, lines: edited ? [...LINES[0], '// more'] : LINES[0] } },
    graph = { ...REST, app: { name: 'shop', ...(edited && { edited }) }, graphs: NEW.map(p => p.graph), nodes: NEW.flatMap(p => p.nodes), edges: [], loops: [], sources };
  const whole = {
    rest: REST, pictures: NEW, order: [[0, 0, NEW.map(p => p.graph.id)]], lines: { 'mail.ts': [[0, 0, ['mail']]], 'orders.ts': [[0, 0, LINES[0]]] }, files: [[0, 0, ['mail.ts', 'orders.ts']]], findings: [], found: [],
  };
  const more = Array.from({ length: older }, (_, i) => ({ id: `${i + 10}`.padEnd(40, 'a'), title: `Older ${i + 1}`, at: 1.69e9 - i * 86400, files: 1, lines: 9, ...(i % 9 > 3 && { same: true }) }));
  const beside = {
    'newest.js': 'window.WHORL_NEWEST={"run":"r","number":1,"first":1}',
    'history/stops.js': `window.WHORL_HISTORY=${JSON.stringify({ made_by: 'x', start, stops: [...STOPS.slice(0, first), ...more], places: {}, beyond: [] })}`,
    'history/whole.js': packed('WHORL_WHOLE', whole),
    [`history/${STOPS[2].id}.js`]: packed(`WHORL_BACK["${STOPS[2].id}"]`, STEP),
  };
  more.filter(stop => !stop.same).forEach(({ id }, i) => (beside[`history/${id}.js`] = packed(`WHORL_BACK["${id}"]`, i % 2 ? STEP : FORTH)));
  const findings = { schema_version: 1, graph_rev: '1', rules: {}, findings: [] };
  await openMap(page, { graph, findings, live: { run: 'r', number: 1, first: 1, commit: { ...STOPS[0], branch: 'main' } } }, { beside, ...options });
  await expect.poll(() => page.evaluate(() => window.__whorl.S.marks.length)).toBeGreaterThanOrEqual(first);
  return beside;
}

/**
 * Get everything that is drawn on the map, but not which box the keyboard is on.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<string>
 *     The drawing.
 */
const drawing = async page => (await page.locator('#world').innerHTML()).replace(/ tabindex="-?\d"/g, '');

/**
 * Get where a box is on the map.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * id : string
 *     The box.
 *
 * Returns
 * -------
 * Promise<Object>
 *     Its `x` and `y`.
 */
const placeOf = (page, id) => page.evaluate(id => ({ ...window.__whorl.g(window.__whorl.S.cur).nodes.find(n => n.id === id)._p }), id);

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('it goes back to a commit with every box in its place, and comes back to the same map', async ({ page }) => {
  await open(page);
  const before = await drawing(page),
    [orders, db] = [await placeOf(page, 'orders.ts'), await placeOf(page, 'db.ts')];
  await page.keyboard.press('l');
  await expect(page.locator('#tline')).toContainText('Live');
  await expect(page.locator('.tlk')).toHaveCount(3);
  await page.locator('.tlk').first().click();
  await expect(page.locator('.pastn')).toContainText('You’re looking at 12 November 2023');
  await expect(page.locator('#tlTitle')).toHaveText('Start with orders');
  await expect(page.locator('#tlAbout')).toHaveText('1111111 · 2 commits ago');
  await expect(box(page, 'mail.ts')).toHaveCount(0);
  expect([await placeOf(page, 'orders.ts'), await placeOf(page, 'db.ts')]).toEqual([orders, db]);
  await expect(page.locator('#pChanges')).toContainText('isn’t known');
  await page.getByRole('button', { name: 'Back to now' }).click();
  await expect(page.locator('.pastn')).toHaveCount(0);
  await expect(page.locator('#tlLive')).toBeVisible();
  expect(await drawing(page)).toBe(before);
});

test('the keys step, and a commit shows what it changed', async ({ page }) => {
  await open(page);
  await page.keyboard.press('.');
  await page.keyboard.press(',');
  await expect(page.locator('#pChanges h2')).toHaveText('Send mail');
  await expect(page.locator('#pChanges')).toContainText('changedsend()');
  await expect(box(page, 'mail.ts')).toHaveClass(/t-new/);
  await page.keyboard.press(',');
  await page.keyboard.press(',');
  await expect(page.locator('#pChanges h2')).toHaveText('Start with orders');
  await page.keyboard.press('.');
  await expect(page.locator('#pChanges h2')).toHaveText('Send mail');
  await page.keyboard.press('l');
  const strip = page.getByRole('slider', { name: 'Commit' });
  await strip.focus();
  await page.keyboard.press('Home');
  await expect(strip).toHaveAttribute('aria-valuetext', /^Start with orders · /);
  await page.keyboard.press('End');
  await expect(strip).toHaveAttribute('aria-valuetext', /^Words · .*no code changed$/);
  await expect(page.locator('.pastn')).toHaveCount(0);
});

test('two commits are compared, and what changed between them is lit', async ({ page }) => {
  await open(page);
  await page.keyboard.press('l');
  await page.locator('.tlk').first().click();
  const tab = page.locator('#pChanges');
  await expect(tab).toContainText('functions then');
  await page.getByRole('button', { name: 'What changed since then' }).click();
  await expect(tab.locator('h2')).toHaveText('From 12 November 2023 to now');
  await expect(tab).toContainText('2 commits · 2 files');
  await expect(tab).toContainText('changedsend()');
  await expect(page.locator('.pastn')).toContainText('What changed from');
  await expect(box(page, 'mail.ts')).toHaveClass(/t-new/);
  await expect(page.locator('.tlk.base')).toHaveAttribute('data-mark', '2');
  await page.keyboard.press(',');
  await expect(page.locator('#tlAbout')).toContainText('1 commit ago · compared with 1111111');
  await tab.getByRole('button', { name: 'Stop comparing' }).click();
  await expect(tab.locator('h2')).toHaveText('Send mail');
  await page.locator('.tlk').first().click({ modifiers: ['Shift'] });
  await expect(tab.locator('h2')).toContainText('From 12 November 2023 to 13');
  await page.keyboard.press(',');
  await expect(tab.locator('h2')).toHaveText('Start with orders');
  await page.locator('#tlNow').click();
  await expect(page.locator('.pastn')).toHaveCount(0);
});

test('a long way back and forth ends on the same map', async ({ page }) => {
  await open(page, { older: 60 });
  const before = await drawing(page),
    orders = await placeOf(page, 'orders.ts'),
    at = () => page.evaluate(() => window.__whorl.S.past?.at ?? 0);
  for (const [key, last] of [[',', 62], ['.', 0]]) {
    for (let i = await at(); i !== last; i += Math.sign(last - i)) {
      await page.keyboard.press(key);
      await expect.poll(at, { intervals: [10] }).toBe(i + Math.sign(last - i));
      expect(await placeOf(page, 'orders.ts')).toEqual(orders);
    }
  }
  expect(await drawing(page)).toBe(before);
});

test('a function that had another name is followed, and one that is gone comes back', async ({ page }) => {
  await open(page, { hash: '#fn-send' });
  await page.keyboard.press(',');
  await page.keyboard.press(',');
  await expect.poll(async () => (await where(page)).cur).toBe('fn-post');
  await page.getByRole('tab', { name: 'Code' }).click();
  await expect(page.locator('#codep')).toContainText('save()');
  await page.keyboard.press('l');
  await page.locator('#tlNow').click();
  await expect.poll(async () => (await where(page)).cur).toBe('fn-send');
  await page.evaluate(() => (location.hash = '#file-m'));
  await expect.poll(async () => (await where(page)).cur).toBe('file-m');
  await page.locator('.tlk').first().click();
  await expect.poll(async () => (await where(page)).cur).toBe('dir');
  await page.locator('#tlNow').click();
  await expect.poll(async () => (await where(page)).cur).toBe('file-m');
});

test('edits that are not committed have a mark of their own', async ({ page }) => {
  await open(page, { edited: true, hash: '#fn-send' });
  await page.keyboard.press('l');
  await expect(page.locator('.tlk')).toHaveCount(4);
  await expect(page.locator('#tlTitle')).toHaveText('Now, not committed');
  await page.keyboard.press(',');
  await expect(page.locator('#tlTitle')).toHaveText('Words');
  await expect(page.locator('.pastn')).toBeVisible();
  await page.keyboard.press(',');
  await page.keyboard.press(',');
  await page.keyboard.press(',');
  await expect.poll(async () => (await where(page)).cur).toBe('fn-post');
});

test('the address names the commit, and opens the page there', async ({ page }) => {
  await open(page, { hash: '#file-o@1111111' });
  await expect(page.locator('.pastn')).toBeVisible();
  expect((await where(page)).cur).toBe('file-o');
  await expect(box(page, 'post()')).toHaveCount(1);
  await box(page, 'post()').dblclick();
  await expect.poll(() => page.evaluate(() => location.hash)).toBe('#fn-post@1111111');
  await page.goBack();
  await expect.poll(async () => (await where(page)).cur).toBe('file-o');
  await expect(page.locator('.pastn')).toBeVisible();
});

test('it plays from the oldest commit to now', async ({ page }) => {
  await open(page);
  await page.keyboard.press('l');
  await page.getByRole('button', { name: 'Play the commits' }).click();
  await expect(page.locator('#tlTitle')).toHaveText('Start with orders');
  await expect(page.getByRole('button', { name: 'Pause' })).toBeVisible();
  await expect(page.locator('#tlLive')).toBeVisible({ timeout: 4000 });
  await expect(page.getByRole('button', { name: 'Play the commits' })).toBeVisible();
});

test('it says so when a part of the history is missing', async ({ page }) => {
  const beside = await open(page, { start: 'more' });
  delete beside[`history/${STOPS[2].id}.js`];
  await page.keyboard.press(',');
  await page.keyboard.press(',');
  await expect(page.locator('.toast')).toContainText('can’t be shown');
  await expect(page.locator('#pChanges h2')).toHaveText('Send mail');
  await expect(page.locator('#pChanges')).toContainText('isn’t known');
});

test('the tool bar stays off the inspector, however narrow the page is', async ({ page }) => {
  await open(page);
  for (const width of [1280, 1440, 1600, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    await expect
      .poll(() => page.evaluate(() => document.getElementById('side').getBoundingClientRect().left - document.getElementById('tbar').getBoundingClientRect().right))
      .toBeGreaterThan(0);
  }
});

test('it says so when there is no history', async ({ page }) => {
  await open(page, { edited: true, start: 'no code', first: 0 });
  await page.keyboard.press('l');
  await expect(page.locator('#tline')).toContainText('No past commits are mapped yet');
});

test('commits appear while they are being mapped', async ({ page }) => {
  const scripts = await open(page, { start: 'filling', first: 1 });
  await page.keyboard.press('l');
  await expect(page.locator('#tline')).toContainText('are being mapped');
  scripts['history/stops.js'] = `window.WHORL_HISTORY=${JSON.stringify({ made_by: 'x', start: 'first', stops: STOPS, places: {}, beyond: [] })}`;
  await expect(page.locator('.tlk')).toHaveCount(3);
});

for (const theme of ['dark', 'light'])
  test(`the timeline has no accessibility failure in the ${theme} theme`, async ({ page }) => {
    await open(page);
    await page.evaluate(theme => (document.documentElement.dataset.theme = theme), theme);
    await page.keyboard.press('l');
    await page.locator('.tlk').first().click();
    await expect(page.locator('.pastn')).toBeVisible();
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(violations.map(v => [v.id, v.nodes.map(n => n.target)])).toEqual([]);
  });
