/** An open page catches up with new commits, and stays where it was. */

import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/** The commits of the made-up repo, oldest first. */
const COMMITS = ['Start', 'Add a mailer', 'Stop sending'].map((title, i) => ({ id: `${i}`.repeat(40), title, at: 1.7e9 + i, branch: 'main' }));

/**
 * Make a picture as a change holds it.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The picture.
 * boxes : Array<Array>
 *     The id, kind, column, row and, to open one, picture of each box.
 * wires : Array<Array<string>>
 *     The boxes each wire joins.
 *
 * Returns
 * -------
 * Object
 *     `graph`, `nodes` and `edges`.
 */
const picture = (graph, boxes, wires = []) => ({
  graph,
  nodes: boxes.map(([id, kind, x, y, opens]) => ({ id: `${graph.id}#${id}`, kind, label: id, pos: { x, y }, ...(graph.start_line && { lines: [graph.start_line] }), ...(opens && { opens: [opens] }) })),
  edges: wires.map(([from, to]) => ({ from: `${graph.id}#${from}`, to: `${graph.id}#${to}`, kind: 'call', source: 'static', count: 1 })),
});

/** The front page before: two files, one calling the other. */
const FRONT = picture({ id: 'dir', title: 'shop', layer: 'L0', kind: 'folder' }, [['orders.ts', 'file', 0, 0, 'file-o'], ['db.ts', 'file', 1, 0]], [['orders.ts', 'db.ts']]);

/** The front page after: the engine would put the new file first, and move the others. */
const FRONT_AFTER = picture({ id: 'dir', title: 'shop', layer: 'L0', kind: 'folder' }, [['mail.ts', 'file', 0, 0], ['orders.ts', 'file', 0, 1, 'file-o'], ['db.ts', 'file', 2, 1]], [['orders.ts', 'db.ts'], ['orders.ts', 'mail.ts']]);

/** The front page once `orders.ts` is deleted. */
const FRONT_LEFT = picture({ id: 'dir', title: 'shop', layer: 'L0', kind: 'folder' }, [['db.ts', 'file', 0, 0]]);

/** The file `orders.ts`, and its one function. */
const FILE = picture({ id: 'file-o', title: 'orders.ts', layer: 'L1', kind: 'file', file: 'orders.ts', start_line: 1 }, [['send()', 'function', 0, 0, 'fn-send']]);
/** The function. */
const SEND = picture({ id: 'fn-send', title: 'send()', layer: 'L2', kind: 'function', file: 'orders.ts', start_line: 1, end_line: 3 }, [['fn', 'function', 0, 0]]);

/** The findings, which are none. */
const NONE = { schema_version: 1, graph_rev: '1', rules: {}, findings: [] };

/**
 * Write the scripts of a stop.
 *
 * Parameters
 * ----------
 * beside : Object
 *     The scripts beside the page, which gets them.
 * number : number
 *     The stop.
 * change : Object
 *     `pictures`, `order` and `sources`.
 */
function commit(beside, number, { pictures, order, sources }) {
  const change = { commit: COMMITS[number - 1], findings: NONE, rest: { app: { name: 'shop' }, machines: [] }, pictures, order, sources, files: Object.keys(sources) };
  beside[`changes/${number}.js`] = `window.WHORL_CHANGES[${number}]=${JSON.stringify(change)}`;
  beside['newest.js'] = `window.WHORL_NEWEST={"run":"r","number":${number},"first":1}`;
}

/** The change of the second commit: a new file, and another line in `send()`. */
const SECOND = {
  pictures: [FRONT_AFTER],
  order: ['dir', 'file-o', 'fn-send'],
  sources: { 'orders.ts': { start_line: 1, lines: ['function send() {', '  mail()', '}'] } },
};

/**
 * Open the page on the first commit.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * options : Object, optional
 *     What `openMap` takes.
 *
 * Returns
 * -------
 * Promise<Object>
 *     The scripts beside the page.
 */
async function open(page, options) {
  const beside = { 'newest.js': 'window.WHORL_NEWEST={"run":"r","number":1,"first":1}' },
    all = [FRONT, FILE, SEND];
  const graph = {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' }, graphs: all.map(p => p.graph), nodes: all.flatMap(p => p.nodes), edges: all.flatMap(p => p.edges),
    loops: [], machines: [], sources: { 'orders.ts': { start_line: 1, lines: ['function send() {', '  save()', '}'] } },
  };
  await openMap(page, { graph, findings: NONE, live: { run: 'r', number: 1, first: 1, commit: COMMITS[0] } }, { beside, ...options });
  return beside;
}

/**
 * Get where every box of the open picture is on the map.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<Object>
 *     `x,y` by the box's id.
 */
const places = page => page.evaluate(() => Object.fromEntries(window.__whorl.g(window.__whorl.S.cur).nodes.map(n => [n.id, `${n._p.x},${n._p.y}`])));

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('a commit appears by itself, lit, and no box that was there moves', async ({ page }) => {
  const beside = await open(page),
    before = await places(page);
  await page.getByRole('tab', { name: 'Changes' }).click();
  await expect(page.locator('#pChanges')).toContainText('Leave this page open');
  commit(beside, 2, SECOND);
  await expect(page.locator('#pChanges h2')).toHaveText('Add a mailer', { timeout: 2000 });
  const after = await places(page);
  expect(after).toMatchObject(before);
  expect(Object.keys(after)).toContain('mail.ts');
  await expect(box(page, 'mail.ts')).toHaveClass(/t-new/);
  await expect(box(page, 'orders.ts')).toHaveClass(/t-changed/);
  await expect(box(page, 'db.ts')).not.toHaveClass(/t-/);
  await expect(page.locator('.e.added')).not.toHaveCount(0);
  await page.locator('#chLit').click();
  await expect(page.locator('.t-new, .t-changed, .e.added')).toHaveCount(0);
  await page.getByRole('button', { name: /send\(\)/ }).last().click();
  expect((await where(page)).cur).toBe('file-o');
});

test('it stays on the picture that is open, and goes up when that one is gone', async ({ page }) => {
  const beside = await open(page, { hash: '#fn-send' });
  commit(beside, 2, SECOND);
  await expect.poll(() => page.evaluate(() => window.__whorl.S.stops.length)).toBe(1);
  expect((await where(page)).cur).toBe('fn-send');
  await page.getByRole('tab', { name: 'Code' }).click();
  await expect(page.locator('#codep')).toContainText('mail()');
  commit(beside, 3, { pictures: [FRONT_LEFT], order: ['dir'], sources: {} });
  await expect.poll(async () => (await where(page)).cur).toBe('dir');
  await page.getByRole('tab', { name: 'Changes' }).click();
  await expect(page.locator('#pChanges')).toContainText('gone');
  await expect(page.locator('.che')).toContainText('Add a mailer');
});

test('it waits while someone searches, and stops when told to', async ({ page }) => {
  const beside = await open(page);
  await page.keyboard.press('Control+k');
  commit(beside, 2, SECOND);
  await page.waitForTimeout(1500);
  expect(await page.evaluate(() => window.__whorl.S.stops.length)).toBe(0);
  await page.keyboard.press('Escape');
  await expect.poll(() => page.evaluate(() => window.__whorl.S.stops.length)).toBe(1);
  await page.getByRole('tab', { name: 'Changes' }).click();
  await page.locator('#chFollow').click();
  commit(beside, 3, { pictures: [FRONT_LEFT], order: ['dir'], sources: {} });
  await page.waitForTimeout(1500);
  expect(await page.evaluate(() => window.__whorl.S.stops.length)).toBe(1);
});

test('a page that slept through too much loads itself again', async ({ page }) => {
  const beside = await open(page),
    loaded = page.waitForEvent('load');
  beside['newest.js'] = 'window.WHORL_NEWEST={"run":"r","number":90,"first":40}';
  await loaded;
});

test('a map of no repo has no Changes tab and asks for nothing', async ({ page }) => {
  const outside = await openMap(page, { graph: { schema_version: 1, graph_rev: '1', app: { name: 'x' }, graphs: [FRONT.graph], nodes: FRONT.nodes.map(({ opens, ...n }) => n), edges: FRONT.edges, loops: [], machines: [], sources: {} }, findings: NONE });
  await page.waitForTimeout(1300);
  await expect(page.getByRole('tab', { name: 'Changes' })).toHaveCount(0);
  expect(outside).toEqual([]);
});

for (const [name, options] of [
  ['dark', { colorScheme: 'dark' }],
  ['light, on a phone', { colorScheme: 'light', viewport: { width: 390, height: 844 } }],
])
  test(`axe finds nothing at AA on a page that caught up: ${name}`, async ({ browser }) => {
    const context = await browser.newContext({ reducedMotion: 'reduce', ...options }),
      page = await context.newPage(),
      beside = await open(page);
    commit(beside, 2, SECOND);
    await expect(box(page, 'mail.ts')).toHaveClass(/t-new/);
    await page.getByRole('tab', { name: 'Changes' }).click();
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
    expect(violations.map(v => `${v.id}: ${v.nodes[0].html.slice(0, 90)}`)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await context.close();
  });
