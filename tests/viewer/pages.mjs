/** Opens the built viewer, and the demo it was ported from, on the Shopfront map. */

import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

/**
 * Read a file of the repo.
 *
 * Parameters
 * ----------
 * file : string
 *     Its path from the root.
 *
 * Returns
 * -------
 * string
 *     What it says.
 */
const read = file => fs.readFileSync(fileURLToPath(new URL(`../../${file}`, import.meta.url)), 'utf8');

/** The address the tests serve the built viewer at. */
const VIEWER = 'http://viewer.test/';
/** The address they serve the demo at. */
const DEMO = 'http://demo.test/';

/** The Shopfront map. */
export const graph = JSON.parse(read('fixtures/shopfront/graph.json'));
/** Its findings. */
export const findings = JSON.parse(read('fixtures/shopfront/findings.json'));

/**
 * Answer the page's requests from memory. Nothing leaves the machine.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * files : Object
 *     The answer for each address.
 * beside : Object, optional
 *     What each other script beside the viewer says, by its path from there.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The addresses of requests to anywhere else, which all fail. It fills as they happen.
 */
async function serve(page, files, beside = {}) {
  const outside = [];
  await page.route('**/*', route => {
    const url = route.request().url().split(/[?#]/)[0];
    if (files[url]) return route.fulfill(files[url]);
    const script = beside[url.replace(VIEWER, '')];
    if (script) return route.fulfill({ contentType: 'text/javascript', body: script });
    outside.push(url);
    return route.abort();
  });
  return outside;
}

/**
 * Wait until a picture is drawn and can be zoomed.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Notes
 * -----
 * For its first 0.6 s on a picture the viewer ignores zoom, so that a flick doesn't run through two layers.
 */
export async function settled(page) {
  await page.waitForSelector('#world .n');
  await page.waitForTimeout(700);
}

/**
 * Open the built viewer on the Shopfront map.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * options : Object
 *     `at`, the place to open, and what `openMap` takes.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The requests it made to anywhere else.
 */
export const openBuilt = (page, { at, ...options } = {}) => openMap(page, { graph, findings, at }, options);

/**
 * Open the built viewer on any map.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * map : Object
 *     `graph`, `findings` and, to start somewhere, `at`.
 * options : Object
 *     `hash`, the end of the address, `tour`, whether to show the tour, and `beside`, other scripts beside the page, by path. A
 *     script added to `beside` later is there from then on.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The requests it made to anywhere else.
 */
export async function openMap(page, map, { hash = '', tour = false, beside = {} } = {}) {
  const outside = await serve(page, {
    [VIEWER]: { contentType: 'text/html', body: read('viewer/dist/index.html') },
    [`${VIEWER}data.js`]: {
      contentType: 'text/javascript',
      body: `window.WHORL=${JSON.stringify(map)}`,
    },
  }, beside);
  if (!tour) await page.addInitScript(() => localStorage.setItem('whorl-tour', '1'));
  await page.goto(VIEWER + hash);
  await settled(page);
  return outside;
}

/**
 * Open the demo.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * options : Object
 *     `hash`, the end of the address, and `tour`, whether to show the tour.
 *
 * Returns
 * -------
 * Promise<Array<string>>
 *     The requests it made to anywhere else.
 *
 * Notes
 * -----
 * Its rule ids are renamed as the viewer's are, so that a comparison of the two finds no difference there.
 */
export async function openDemo(page, { hash = '', tour = false } = {}) {
  const html = read('prototype/whorl-demo-v4.html')
    .replace(/\bLM(?=\d)/g, 'WH').replace(/\blm-(?=(?:[0-9a-f]{4}|s\d{3})\b)/g, 'wh-').replace(/__lm\b/g, '__whorl');
  const outside = await serve(page, { [DEMO]: { contentType: 'text/html', body: html } });
  if (!tour) await page.addInitScript(() => localStorage.setItem('lm-tour', '1'));
  await page.goto(DEMO + hash);
  await settled(page);
  return outside;
}

/**
 * The page the behaviour tests run on.
 *
 * Notes
 * -----
 * `WHORL_PAGE=demo` runs them on the demo instead, to tell a bug in the port from one it inherited.
 */
export const openViewer = process.env.WHORL_PAGE === 'demo' ? openDemo : openBuilt;

/**
 * Ask the page where it is.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<Object>
 *     The parts of the page's state that tests ask about, and how the map is moved (`x`, `y`) and scaled (`k`).
 */
export const where = page => page.evaluate(() => {
  const { S } = window.__whorl;
  const [x, y, k] = document.getElementById('world').getAttribute('transform').match(/-?\d[\d.e-]*/g).map(Number);
  const pick = names => Object.fromEntries(names.map(n => [n, S[n]]));
  return {
    x, y, k, playing: !!S.play, step: S.play?.i,
    ...pick(['cur', 'trail', 'selNode', 'sel', 'mode', 'tool', 'lp', 'rp', 'cons', 'bare', 'heat', 'mod', 'only', 'diff', 'itab', 'drill',
      'snap', 'rpFull']),
  };
});

/**
 * Find a box on the map.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * id : string
 *     The box's id on its picture.
 *
 * Returns
 * -------
 * Locator
 *     The box.
 */
export const box = (page, id) => page.locator(`#world .n[data-id="${id}"]`);

/**
 * Find the middle of something on the page.
 *
 * Parameters
 * ----------
 * locator : Locator
 *     What to measure.
 *
 * Returns
 * -------
 * Promise<Object>
 *     `x` and `y` in pixels.
 */
export const center = async locator => {
  const b = await locator.boundingBox();
  return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
};

/**
 * Find a spot on the map away from boxes, wires and panels.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<Object|null>
 *     `x` and `y` in pixels, or null when there is none.
 */
export const emptySpot = page => page.evaluate(() => {
  for (let y = 180; y < innerHeight - 120; y += 20) {
    for (let x = 60; x < innerWidth - 20; x += 20) {
      const near = [[0, 0], [16, 0], [-16, 0], [0, 16], [0, -16]].map(([dx, dy]) => document.elementFromPoint(x + dx, y + dy));
      if (near.every(e => e?.id === 'svg')) return { x, y };
    }
  }
  return null;
});
