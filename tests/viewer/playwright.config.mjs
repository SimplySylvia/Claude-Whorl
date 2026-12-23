/** How Playwright runs the viewer's tests. */

import { defineConfig } from '@playwright/test';

export default defineConfig({
  testMatch: '*.spec.mjs',
  outputDir: '../../.playwright',
  fullyParallel: true,
  reporter: process.env.CI ? [['list'], ['github']] : 'line',
  use: { browserName: 'chromium', trace: 'off' },
});
