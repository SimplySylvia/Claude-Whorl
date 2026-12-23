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

export async function openViewer(page, { hash = '', tour = false } = {}) {
  const outside = await serve(page, {
    [VIEWER]: { contentType: 'text/html', body: read('viewer/dist/index.html') },
    [`${VIEWER}data.js`]: {
      contentType: 'text/javascript',
      body: `window.WHORL=${JSON.stringify({ graph, findings })}`,
    },
  });
  if (!tour) await page.addInitScript(() => localStorage.setItem('whorl-tour', '1'));
  await page.goto(VIEWER + hash);
  await page.waitForSelector('#world .n');
  return outside;
}

/** The demo, with its rule ids renamed as the viewer's are, so that text is no difference. */
export async function openDemo(page) {
  const html = read('prototype/whorl-demo-v4.html')
    .replace(/\bLM(?=\d)/g, 'WH').replace(/\blm-(?=(?:[0-9a-f]{4}|s\d{3})\b)/g, 'wh-').replace(/__lm\b/g, '__whorl');
  await serve(page, { [DEMO]: { contentType: 'text/html', body: html } });
  await page.addInitScript(() => localStorage.setItem('lm-tour', '1'));
  await page.goto(DEMO);
  await page.waitForSelector('#world .n');
}
