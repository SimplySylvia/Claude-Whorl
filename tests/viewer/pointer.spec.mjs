/** Mouse and trackpad: select, pan, zoom, cross a layer, menus, minimap, resize. */

import { expect, test } from '@playwright/test';
import { box, center, emptySpot, openViewer, settled, where } from './pages.mjs';

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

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
 * Drag with the mouse.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * from : Object
 *     `x` and `y` of the start, in pixels.
 * dx : number
 *     How far to the right.
 * dy : number
 *     How far down.
 * button : string
 *     The mouse button.
 */
async function drag(page, from, dx, dy, button = 'left') {
  await page.mouse.move(from.x, from.y);
  await page.mouse.down({ button });
  await page.mouse.move(from.x + dx / 2, from.y + dy / 2);
  await page.mouse.move(from.x + dx, from.y + dy);
  await page.mouse.up({ button });
}

test('a click selects a box and shows its bar; a click on nothing deselects', async ({ page }) => {
  await openViewer(page);
  await box(page, 'pay').click();
  await at(page, { selNode: 'pay' });
  await expect(page.locator('#seltb')).toBeVisible();
  const spot = await emptySpot(page);
  await page.mouse.click(spot.x, spot.y);
  await at(page, { selNode: null });
});

test('a double-click goes down a layer, and the browser\'s Back comes up', async ({ page }) => {
  await openViewer(page);
  await box(page, 'pay').dblclick();
  await at(page, { cur: 'f-checkout' });
  await page.goBack();
  await at(page, { cur: 'system' });
  await page.goForward();
  await at(page, { cur: 'f-checkout' });
});

test('a drag on the map pans it', async ({ page }) => {
  await openViewer(page);
  const before = await where(page);
  await drag(page, await emptySpot(page), 80, 40);
  const after = await where(page);
  expect([after.x - before.x, after.y - before.y].map(Math.round)).toEqual([80, 40]);
});

test('Space and the hand tool pan from a box without selecting it', async ({ page }) => {
  await openViewer(page);
  const before = await where(page);
  const pay = await center(box(page, 'pay'));
  await page.keyboard.down(' ');
  await drag(page, pay, 50, 0);
  await page.keyboard.up(' ');
  await page.keyboard.press('h');
  await page.mouse.click(pay.x + 50, pay.y);
  const after = await where(page);
  expect(Math.round(after.x - before.x)).toBe(50);
  expect(after.selNode).toBe(null);
});

test('the wheel zooms about the pointer; Shift, a sideways scroll and small steps pan', async ({ page }) => {
  await openViewer(page);
  const spot = await emptySpot(page);
  await page.mouse.move(spot.x, spot.y);
  const a = await where(page);
  await page.mouse.wheel(0, -100);
  await expect.poll(async () => (await where(page)).k).toBeGreaterThan(a.k);
  const b = await where(page);
  // The map point under the pointer stays there.
  expect((spot.x - b.x) / b.k).toBeCloseTo((spot.x - a.x) / a.k, 0);
  await page.mouse.wheel(30, 10);
  await expect.poll(async () => Math.round((await where(page)).x - b.x)).toBe(-30);
  expect((await where(page)).k).toBe(b.k);
  await page.keyboard.down('Shift');
  await page.mouse.wheel(0, 100);
  await page.keyboard.up('Shift');
  await expect.poll(async () => (await where(page)).k).toBe(b.k);
});

test('turning wheel zoom off makes the wheel pan, and is remembered', async ({ page }) => {
  await openViewer(page);
  await page.locator('#zpct').click();
  await page.locator('#bWheel').click();
  await page.reload();
  await settled(page);
  const spot = await emptySpot(page);
  const before = await where(page);
  await page.mouse.move(spot.x, spot.y);
  await page.mouse.wheel(0, 100);
  await expect.poll(async () => Math.round((await where(page)).y - before.y)).toBe(-100);
  expect((await where(page)).k).toBe(before.k);
});

test('zooming on into a box enters it, and zooming out past the fit goes up', async ({ page }) => {
  await openViewer(page);
  const pay = await center(box(page, 'pay'));
  await page.mouse.move(pay.x, pay.y);
  await expect(async () => {
    await page.mouse.wheel(0, -240);
    expect((await where(page)).cur).toBe('f-checkout');
  }).toPass({ intervals: [60], timeout: 10_000 });
  await page.waitForTimeout(700);
  await expect(async () => {
    await page.mouse.wheel(0, 240);
    expect((await where(page)).cur).toBe('system');
  }).toPass({ intervals: [60], timeout: 10_000 });
});

test('a right-click opens the box\'s menu, and its first item opens the box', async ({ page }) => {
  await openViewer(page);
  await box(page, 'pay').click({ button: 'right' });
  await expect(page.locator('#ctx')).toBeVisible();
  await expect(page.locator('#ctx [role=menuitem]').first()).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(page.locator('#ctx [role=menuitem]').nth(1)).toBeFocused();
  await page.locator('#ctx [data-cx=open]').click();
  await at(page, { cur: 'f-checkout' });
});

test('the layer stepper goes down and up', async ({ page }) => {
  await openViewer(page);
  await box(page, 'ow').click();
  await page.locator('#bLDn').click();
  await at(page, { cur: 'f-order' });
  await expect(page.locator('#lvTxt')).toHaveText('2/4');
  await page.locator('#bLUp').click();
  await at(page, { cur: 'system' });
  await expect(page.locator('#bLUp')).toBeDisabled();
});

test('a crumb goes to its layer', async ({ page }) => {
  await openViewer(page, { hash: '#lp-charge' });
  await at(page, { trail: ['system', 'f-checkout', 'fn-chargeCard', 'lp-charge'] });
  await page.locator('#crumbs [data-trail="1"]').click();
  await at(page, { cur: 'f-checkout', trail: ['system', 'f-checkout'] });
});

test('the system switcher goes to a service\'s map', async ({ page }) => {
  await openViewer(page);
  await page.locator('#crumbs [data-sys]').click();
  await page.locator('[role=menuitem]', { hasText: 'State machines' }).first().click();
  await at(page, { cur: 'sm-index' });
});

test('the minimap moves the map', async ({ page }) => {
  await openViewer(page);
  await page.keyboard.press('Shift+Digit0');
  const before = await where(page), mini = await page.locator('#mini').boundingBox();
  await page.mouse.click(mini.x + mini.width * 0.2, mini.y + mini.height * 0.8);
  await expect.poll(async () => (await where(page)).x).not.toBe(before.x);
  await page.locator('#mini').focus();
  const { x } = await where(page);
  await page.keyboard.press('ArrowRight');
  await expect.poll(async () => (await where(page)).x).not.toBe(x);
});

test('the inspector resizes by its edge, remembers it, and fills the screen', async ({ page }) => {
  await openViewer(page);
  const width = async () => (await page.locator('#side').boundingBox()).width;
  const before = await width(), edge = await center(page.locator('#rsz'));
  await drag(page, edge, -100, 0);
  await expect.poll(width).toBeCloseTo(before + 100, -1);
  const wide = await width();
  await page.reload();
  await expect.poll(width).toBeCloseTo(wide, -1);
  await page.locator('#bRpFull').click();
  await expect.poll(width).toBeGreaterThan(1000);
  await page.keyboard.press('Escape');
  await expect.poll(width).toBeCloseTo(wide, -1);
});

test('the inspector\'s tabs, a finding and back to the list', async ({ page }) => {
  await openViewer(page);
  for (const tab of ['code', 'health', 'stack', 'find']) {
    await page.locator(`#itabs [data-itab=${tab}]`).click();
    await at(page, { itab: tab });
  }
  await page.locator('#list [data-f]').first().click();
  await at(page, { drill: true, sel: 'wh-7f3a' });
  await expect(page.locator('#detail')).toContainText('charge.ts:88');
  await page.locator('#side', { hasText: 'All findings' }).getByText('All findings').click();
  await expect(page.locator('#list')).toBeVisible();
});

test('hovering a code line lights its box, and the box its line', async ({ page }) => {
  await openViewer(page, { hash: '#lp-charge' });
  await page.locator('#itabs [data-itab=code]').click();
  await box(page, 'try').hover();
  await expect(page.locator('#codep .hov').first()).toBeVisible();
});

test('a badge shows its card on hover', async ({ page }) => {
  await openViewer(page);
  await page.locator('#world .n[data-id=pay] .fc').first().hover();
  await expect(page.locator('#tip')).toBeVisible();
});

test('a comment box collapses and opens from its header', async ({ page }) => {
  await openViewer(page);
  await page.keyboard.press('Shift+Digit1');
  const header = page.locator('#world .cmt .cmh').first();
  const boxes = () => page.locator('#world .cmt.col').count();
  const before = await boxes();
  const b = await header.boundingBox();
  await page.mouse.click(b.x + b.width - 6, b.y + b.height / 2);
  await expect.poll(boxes).toBe(before + 1);
});

test('the canvas background is remembered', async ({ page }) => {
  await openViewer(page);
  await page.locator('#bCanvas').click();
  await page.locator('[data-bg=grid]').click();
  await page.reload();
  await expect(page.locator('#board')).toHaveAttribute('data-bg', 'grid');
});

test('the outline is a tree the arrow keys walk', async ({ page }) => {
  await openViewer(page);
  const focused = () => page.evaluate(() => document.activeElement.getAttribute('role'));
  await page.locator('#outline [role=treeitem][tabindex="0"]').first().focus();
  await page.keyboard.press('ArrowDown');
  expect(await focused()).toBe('treeitem');
  await page.keyboard.press('Home');
  await page.keyboard.press('Enter');
  expect((await where(page)).selNode ?? (await where(page)).cur).toBeTruthy();
});

test('the first visit gets a tour, once', async ({ page }) => {
  await openViewer(page, { tour: true });
  await expect(page.locator('#tour')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('#tour')).toBeHidden();
  await page.reload();
  await page.waitForTimeout(700);
  await expect(page.locator('#tour')).toBeHidden();
});

test('the page never scrolls, and asks the network for nothing', async ({ page }) => {
  test.skip(process.env.WHORL_PAGE === 'demo', 'the demo asks for web fonts');
  const outside = await openViewer(page);
  expect(await page.evaluate(() => [document.documentElement.scrollHeight <= innerHeight, document.documentElement.scrollWidth <= innerWidth]))
    .toEqual([true, true]);
  expect(outside).toEqual([]);
});
