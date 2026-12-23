/** Phone: the bottom sheet, and every gesture on the map. */

import { expect, test } from '@playwright/test';
import { box, center, openViewer, where } from './pages.mjs';

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, contextOptions: { reducedMotion: 'reduce' } });

/**
 * Wait until the page is in a state.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * state : Object
 *     The parts of `where` to match.
 *
 * Returns
 * -------
 * Promise<void>
 *     Settles when they match, and fails after a few seconds when they never do.
 */
const at = (page, state) => expect.poll(() => where(page)).toMatchObject(state);

/**
 * Touch the screen with real touch events.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * ...moments : Array<Array<number>>
 *     Where every finger is at each moment, as `[x, y]` pairs.
 */
async function touch(page, ...moments) {
  const cdp = await page.context().newCDPSession(page);
  const send = (type, points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) });
  await send('touchStart', moments[0]);
  for (const points of moments.slice(1)) {
    await send('touchMove', points);
    await page.waitForTimeout(16);
  }
  await send('touchEnd', []);
}

/**
 * List the points of a straight swipe.
 *
 * Parameters
 * ----------
 * from : Array<number>
 *     `[x, y]` of its start.
 * to : Array<number>
 *     `[x, y]` of its end.
 * n : number
 *     How many steps it takes.
 *
 * Returns
 * -------
 * Array<Array<number>>
 *     The points, both ends included.
 */
const line = (from, to, n = 8) => Array.from({ length: n + 1 }, (_, i) => [from[0] + (to[0] - from[0]) * i / n, from[1] + (to[1] - from[1]) * i / n]);

/**
 * Find a box that is clear of the phone's header and sheet.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<Object>
 *     Its `id`, and the `x` and `y` of its middle.
 *
 * Raises
 * ------
 * Error
 *     When there is none.
 */
const visibleBox = async page => {
  for (const id of ['pay', 'cart', 'ow', 'api']) {
    const c = await center(box(page, id));
    if (c.x > 20 && c.x < 370 && c.y > 90 && c.y < 640) return { id, ...c };
  }
  throw new Error('no box in view');
};

test('one finger pans', async ({ page }) => {
  await openViewer(page);
  const before = await where(page);
  await touch(page, ...line([200, 500], [120, 420]).map(p => [p]));
  const after = await where(page);
  expect(after.x).toBeLessThan(before.x - 60);
  expect(after.y).toBeLessThan(before.y - 60);
  // With reduced motion the map stops with the finger.
  await page.waitForTimeout(200);
  expect((await where(page)).x).toBe(after.x);
});

test('a flick keeps going when motion is allowed', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await openViewer(page);
  // It only counts as a flick if the finger lifts within 60 ms of its last move, which a busy machine can miss.
  await expect(async () => {
    await touch(page, ...line([260, 500], [120, 420], 4).map(p => [p]));
    const { x } = await where(page);
    await page.waitForTimeout(150);
    expect((await where(page)).x).toBeLessThan(x - 5);
  }).toPass({ timeout: 15_000 });
});

test('a tap selects, a double-tap goes down', async ({ page }) => {
  await openViewer(page);
  const { id, x, y } = await visibleBox(page);
  await touch(page, [[x, y]]);
  await at(page, { selNode: id });
  await page.waitForTimeout(400);
  const again = await center(box(page, id));
  await touch(page, [[again.x, again.y]]);
  await touch(page, [[again.x, again.y]]);
  await expect.poll(async () => (await where(page)).cur).not.toBe('system');
});

test('a long press opens the box\'s menu, and lifting doesn\'t press it', async ({ page }) => {
  await openViewer(page);
  const { id, x, y } = await visibleBox(page);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
  await expect(page.locator('#ctx')).toBeVisible();
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForTimeout(200);
  await expect(page.locator('#ctx')).toBeVisible();
  await at(page, { selNode: id, cur: 'system' });
});

test('a pinch zooms without changing layer until it is let go', async ({ page }) => {
  await openViewer(page);
  const { k } = await where(page);
  const spread = Array.from({ length: 9 }, (_, i) => [[195 - 20 - i * 6, 400], [195 + 20 + i * 6, 400]]);
  await touch(page, ...spread);
  await expect.poll(async () => (await where(page)).k).toBeGreaterThan(k * 1.3);
  await at(page, { cur: 'system' });
});

test('a two-finger tap zooms out', async ({ page }) => {
  await openViewer(page, { hash: '#f-checkout' });
  const { k } = await where(page);
  await touch(page, [[150, 400], [240, 400]]);
  await expect.poll(async () => (await where(page)).k).toBeCloseTo(k / 1.6, 2);
});

test('the sheet drags between peek, half and full, and a flick moves it one step', async ({ page }) => {
  await openViewer(page);
  await at(page, { snap: 'peek' });
  const grab = async () => { const c = await center(page.locator('#grab')); return [c.x, c.y]; };
  let from = await grab();
  await touch(page, ...line(from, [from[0], from[1] - 260]).map(p => [p]));
  await at(page, { snap: 'half' });
  await page.waitForTimeout(400);
  from = await grab();
  await touch(page, ...line(from, [from[0], 90]).map(p => [p]));
  await at(page, { snap: 'full' });
  await page.waitForTimeout(400);
  from = await grab();
  await touch(page, ...line(from, [from[0], from[1] + 200], 3).map(p => [p]));
  await at(page, { snap: 'half' });
  await page.waitForTimeout(400);
  from = await grab();
  await touch(page, ...line(from, [from[0], from[1] + 200], 3).map(p => [p]));
  await at(page, { snap: 'peek' });
});

test('the sheet\'s tabs: findings, code, layers, console', async ({ page }) => {
  await openViewer(page);
  for (const name of ['Code', 'Layers', 'Console', 'Findings']) {
    await page.locator('#itabs').getByRole('tab', { name }).click();
    await expect(page.locator('#itabs').getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true');
  }
});

test('the top bar goes up a layer, and there is no minimap or keycap', async ({ page }) => {
  await openViewer(page, { hash: '#f-checkout' });
  await expect(page.locator('#mini')).toBeHidden();
  await page.locator('#bUp').click();
  await at(page, { cur: 'system' });
});

test('every control in the bars is at least 40 px', async ({ page }) => {
  await openViewer(page, { hash: '#f-checkout' });
  const small = await page.evaluate(() => [...document.querySelectorAll('#tl button, #tr button, #tbar button, #itabs button')]
    .map(b => [b.id || b.textContent.trim(), b.getBoundingClientRect()])
    .filter(([, r]) => r.width && (r.width < 40 || r.height < 40))
    .map(([n, r]) => `${n} ${Math.round(r.width)}×${Math.round(r.height)}`));
  expect(small).toEqual([]);
});
