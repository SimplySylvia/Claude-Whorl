/** Dark, light and system themes. */

import { expect, test } from '@playwright/test';
import { openBuilt, settled } from './pages.mjs';

/**
 * Read the theme the page is in.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 *
 * Returns
 * -------
 * Promise<string>
 *     `dark` or `light`.
 */
const theme = page => page.evaluate(() => document.documentElement.dataset.theme);

/**
 * Choose a theme in the menu.
 *
 * Parameters
 * ----------
 * page : Page
 *     A Playwright page.
 * name : string
 *     `dark`, `light` or `system`.
 */
const pick = async (page, name) => { await page.locator('.brand').click(); await page.locator(`[data-theme-set=${name}]`).click(); };

test('it is dark, even on a light system', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await openBuilt(page);
  expect(await theme(page)).toBe('dark');
});

test('light is kept for the next visit', async ({ page }) => {
  await openBuilt(page);
  await pick(page, 'light');
  await expect(page.locator('[data-theme-set=light]')).toHaveAttribute('aria-checked', 'true');
  await page.reload();
  await settled(page);
  expect(await theme(page)).toBe('light');
});

test('"System" follows the system as it changes', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await openBuilt(page);
  await pick(page, 'system');
  expect(await theme(page)).toBe('light');
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect.poll(() => theme(page)).toBe('dark');
});
