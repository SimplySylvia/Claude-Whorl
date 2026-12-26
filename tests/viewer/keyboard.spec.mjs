/** Every keyboard shortcut and way to move without a mouse. */

import { expect, test } from '@playwright/test';
import { box, openViewer, where } from './pages.mjs';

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

test.describe('panels', () => {
  test.beforeEach(({ page }) => openViewer(page));

  for (const [key, field, name] of [
    ['o', 'lp', 'the layers panel'],
    ['i', 'rp', 'the inspector'],
    ['`', 'cons', 'the console'],
    ['Control+\\', 'bare', 'the whole interface'],
  ]) {
    test(`${key} toggles ${name}`, async ({ page }) => {
      const before = !!(await where(page))[field];
      await page.keyboard.press(key);
      expect(!!(await where(page))[field]).toBe(!before);
      await page.keyboard.press(key);
      expect(!!(await where(page))[field]).toBe(before);
    });
  }

  test('m toggles the minimap, and it is remembered', async ({ page }) => {
    await expect(page.locator('#mini')).toBeVisible();
    await page.keyboard.press('m');
    await expect(page.locator('#mini')).toBeHidden();
    await page.reload();
    await expect(page.locator('#mini')).toBeHidden();
  });

  test('w opens the wires list', async ({ page }) => {
    await page.keyboard.press('w');
    await expect(page.locator('#wpop')).toBeVisible();
    await page.keyboard.press('w');
    await expect(page.locator('#wpop')).toBeHidden();
  });

  test('? lists the shortcuts, and Esc closes the list', async ({ page }) => {
    await page.keyboard.press('?');
    await expect(page.locator('#dlg')).toContainText('Keyboard shortcuts');
    await page.keyboard.press('Escape');
    await expect(page.locator('#dlg')).not.toHaveClass(/on/);
  });

  for (const key of ['/', 'Control+k', 'Meta+k']) {
    test(`${key} opens search`, async ({ page }) => {
      await page.keyboard.press(key);
      await expect(page.locator('#q')).toBeFocused();
      await page.keyboard.press('Escape');
      await expect(page.locator('#pal')).toBeHidden();
    });
  }

  test('search goes to a box with the arrow keys and Enter', async ({ page }) => {
    await page.keyboard.press('/');
    await page.keyboard.type('chargeCard');
    await expect(page.locator('#results [role=option]').first()).toBeVisible();
    await page.keyboard.press('ArrowDown');
    await expect(page.locator('#results [aria-selected=true]')).toHaveAttribute('data-ri', '1');
    await page.keyboard.press('ArrowUp');
    await page.keyboard.press('Enter');
    await expect(page.locator('#pal')).toBeHidden();
    expect((await where(page)).cur).not.toBe('system');
  });
});

test.describe('views and lenses', () => {
  test.beforeEach(({ page }) => openViewer(page));

  for (const [key, mode] of [['2', 'runtime'], ['3', 'data'], ['4', 'states'], ['1', 'logic']]) {
    test(`${key} shows ${mode}`, async ({ page }) => {
      if (key === '1') await page.keyboard.press('2');
      await page.keyboard.press(key);
      await at(page, { mode });
    });
  }

  test('1 comes back from Data to the picture it left', async ({ page }) => {
    await openViewer(page, { hash: '#f-checkout' });
    await page.keyboard.press('3');
    await at(page, { cur: 'db-map' });
    await page.keyboard.press('1');
    await at(page, { cur: 'f-checkout', mode: 'logic' });
  });

  for (const [key, field] of [['t', 'heat'], ['f', 'only']]) {
    test(`${key} toggles ${field}`, async ({ page }) => {
      await page.keyboard.press(key);
      await at(page, { [field]: true });
      await page.keyboard.press(key);
      await at(page, { [field]: false });
    });
  }

  test('h and v pick the hand and select tools', async ({ page }) => {
    await page.keyboard.press('h');
    await at(page, { tool: 'hand' });
    await page.keyboard.press('v');
    await at(page, { tool: 'select' });
  });
});

test.describe('zoom', () => {
  test.beforeEach(({ page }) => openViewer(page));

  test('Ctrl and plus or minus zoom, Shift 1, 2 and 0 fit, frame the selection and go to 100%', async ({ page }) => {
    const fit = (await where(page)).k;
    await page.keyboard.press('Control+=');
    await expect.poll(async () => (await where(page)).k / fit).toBeCloseTo(1.3, 2);
    await page.keyboard.press('Control+-');
    await expect.poll(async () => (await where(page)).k / fit).toBeCloseTo(1, 2);
    await page.keyboard.press('Shift+Digit0');
    await expect.poll(async () => (await where(page)).k).toBeCloseTo(1, 2);
    await page.keyboard.press('Shift+Digit1');
    await expect.poll(async () => (await where(page)).k).toBeCloseTo(fit, 2);
    await box(page, 'pay').click();
    await page.keyboard.press('Shift+Digit2');
    await expect.poll(async () => (await where(page)).k).toBeGreaterThan(fit * 1.5);
  });
});

test.describe('moving between layers', () => {
  test('arrows move between boxes, Enter goes down, Backspace and Esc go up', async ({ page }) => {
    await openViewer(page);
    await box(page, 'web').focus();
    await page.keyboard.press('ArrowRight');
    await expect(box(page, 'api')).toBeFocused();
    await page.keyboard.press('Enter');
    await at(page, { cur: 'f-checkout', trail: ['system', 'f-checkout'] });
    await expect(page.locator('#world .n:focus')).toHaveCount(1);
    await page.keyboard.press('Backspace');
    await at(page, { cur: 'system' });
  });

  test('Enter opens the selected box', async ({ page }) => {
    await openViewer(page, { hash: '#f-checkout' });
    await box(page, 'charge').click();
    await page.keyboard.press('Enter');
    await at(page, { cur: 'fn-chargeCard' });
  });

  test('Enter on a box with nothing inside selects it', async ({ page }) => {
    await openViewer(page, { hash: '#lp-charge' });
    await box(page, 'try').focus();
    await page.keyboard.press('Enter');
    await at(page, { cur: 'lp-charge', selNode: 'try' });
  });

  test('Esc closes, then deselects, then goes up', async ({ page }) => {
    await openViewer(page, { hash: '#f-checkout' });
    await box(page, 'charge').click();
    await page.locator('#bMenu').click();
    await expect(page.locator('#appm')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.locator('#appm')).toBeHidden();
    await at(page, { selNode: 'charge' });
    await page.evaluate(() => document.activeElement.blur());
    await page.keyboard.press('Escape');
    await at(page, { selNode: null, cur: 'f-checkout' });
    await page.keyboard.press('Escape');
    await at(page, { cur: 'system' });
  });

  test('[ and ] step through the findings', async ({ page }) => {
    await openViewer(page);
    await page.keyboard.press(']');
    const first = (await where(page)).sel;
    expect(first).toMatch(/^wh-/);
    await page.keyboard.press(']');
    const second = (await where(page)).sel;
    expect(second).not.toBe(first);
    await page.keyboard.press('[');
    expect((await where(page)).sel).toBe(first);
  });
});

test.describe('play-through', () => {
  test('p starts it, arrows step, Home and End jump, Space plays, Esc closes', async ({ page }) => {
    await openViewer(page, { hash: '#f-checkout' });
    await page.keyboard.press('p');
    await at(page, { playing: true, step: 0 });
    await expect(page.getByRole('button', { name: 'Play', exact: true })).toBeFocused();
    await page.keyboard.press('ArrowRight');
    await at(page, { step: 1 });
    await page.keyboard.press('ArrowLeft');
    await at(page, { step: 0 });
    await page.keyboard.press('End');
    await expect.poll(async () => (await where(page)).step).toBeGreaterThan(3);
    await page.keyboard.press('Home');
    await at(page, { step: 0 });
    await page.keyboard.press(' ');
    await expect.poll(() => page.evaluate(() => window.__whorl.S.play.on)).toBeTruthy();
    await page.keyboard.press(' ');
    await expect.poll(() => page.evaluate(() => !!window.__whorl.S.play.on)).toBe(false);
    await page.keyboard.press('Escape');
    await at(page, { playing: false });
  });
});

test('letters typed into search are not shortcuts', async ({ page }) => {
  await openViewer(page);
  await page.keyboard.press('/');
  await page.keyboard.type('tfohi');
  await at(page, { heat: undefined, only: false, tool: 'select' });
});
