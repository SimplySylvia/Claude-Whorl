// Opens the built viewer, and the demo it was ported from, on the Shopfront map.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const read = file => fs.readFileSync(fileURLToPath(new URL(`../../${file}`, import.meta.url)), 'utf8');
const VIEWER = 'http://viewer.test/';
const DEMO = 'http://demo.test/';

export const graph = JSON.parse(read('fixtures/shopfront/graph.json'));
export const findings = JSON.parse(read('fixtures/shopfront/findings.json'));

/** Nothing leaves the machine: a request to anywhere else fails, and `outside` keeps its address. */
async function serve(page, files) {
  const outside = [];
  await page.route('**/*', route => {
    const url = route.request().url().split('#')[0];
    if (files[url]) return route.fulfill(files[url]);
    outside.push(url);
    return route.abort();
  });
  return outside;
}

/** For its first 0.6 s on a picture the viewer ignores zoom, so that a flick doesn't run through two layers. */
export async function settled(page) {
  await page.waitForSelector('#world .n');
  await page.waitForTimeout(700);
}

export const openBuilt = (page, { at, ...options } = {}) => openMap(page, { graph, findings, at }, options);

/** The built viewer on any map. */
export async function openMap(page, map, { hash = '', tour = false } = {}) {
  const outside = await serve(page, {
    [VIEWER]: { contentType: 'text/html', body: read('viewer/dist/index.html') },
    [`${VIEWER}data.js`]: {
      contentType: 'text/javascript',
      body: `window.WHORL=${JSON.stringify(map)}`,
    },
  });
  if (!tour) await page.addInitScript(() => localStorage.setItem('whorl-tour', '1'));
  await page.goto(VIEWER + hash);
  await settled(page);
  return outside;
}

/** The demo, with its rule ids renamed as the viewer's are, so that text is no difference. */
export async function openDemo(page, { hash = '', tour = false } = {}) {
  const html = read('prototype/whorl-demo-v4.html')
    .replace(/\bLM(?=\d)/g, 'WH').replace(/\blm-(?=(?:[0-9a-f]{4}|s\d{3})\b)/g, 'wh-').replace(/__lm\b/g, '__whorl');
  const outside = await serve(page, { [DEMO]: { contentType: 'text/html', body: html } });
  if (!tour) await page.addInitScript(() => localStorage.setItem('lm-tour', '1'));
  await page.goto(DEMO + hash);
  await settled(page);
  return outside;
}

/** `WHORL_PAGE=demo` runs the behaviour tests on the demo instead, to tell a bug in the port from one it inherited. */
export const openViewer = process.env.WHORL_PAGE === 'demo' ? openDemo : openBuilt;

/** Where the page is: the state its tests ask about, and how the map is moved and scaled. */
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

export const box = (page, id) => page.locator(`#world .n[data-id="${id}"]`);
export const center = async locator => {
  const b = await locator.boundingBox();
  return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
};
/** An empty spot on the map, away from boxes, wires and panels. */
export const emptySpot = page => page.evaluate(() => {
  for (let y = 180; y < innerHeight - 120; y += 20) {
    for (let x = 60; x < innerWidth - 20; x += 20) {
      const near = [[0, 0], [16, 0], [-16, 0], [0, 16], [0, -16]].map(([dx, dy]) => document.elementFromPoint(x + dx, y + dy));
      if (near.every(e => e?.id === 'svg')) return { x, y };
    }
  }
  return null;
});
