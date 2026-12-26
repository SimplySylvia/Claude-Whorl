/** The viewer on a map that starts with the apps of a repo: where an app leads, and what the Stack tab says. */

import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/** Where the test repo's app lives. */
const APP = { name: 'shop', path: 'apps/api/', manifest: 'package.json' };

/** A small repo with one app that has routes and a folder, and a database with nothing known about it. */
const REPO = {
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'system', title: 'shop', layer: 'L0', kind: 'system' },
      { id: 'dir-api', title: 'apps/api/', layer: 'L0', kind: 'folder' },
      { id: 'routes', title: 'Web routes', layer: 'L0', kind: 'flows-index' },
      { id: 'flow-send', title: 'mails · send', layer: 'L1', kind: 'flow', seed: 'a.ts:1' },
      { id: 'flow-drop', title: 'mails · drop', layer: 'L1', kind: 'flow', seed: 'a.ts:2' },
    ],
    nodes: [
      {
        id: 'system#api', kind: 'service', label: 'api', sub: 'NestJS · 1 route', pos: { x: 0, y: 0 }, opens: ['routes', 'dir-api'],
        repo: APP, tech: { language: 'node', stack: ['NestJS 11'], runs_on: 'A container (Dockerfile)' }, icon: 'gate', logo: 'nestjs',
      },
      {
        id: 'system#ClickHouse', kind: 'db', label: 'ClickHouse', sub: 'database', pos: { x: 1, y: 0 },
        tech: { language: 'db', stack: [], runs_on: 'not said in the repo' }, icon: 'db', logo: 'clickhouse',
      },
      {
        id: 'system#mails', kind: 'queue', label: 'mails', sub: 'Bull queue', pos: { x: 1, y: 1 }, opens: ['flow-send', 'flow-drop'],
        tech: { language: 'queue', stack: ['bull'], runs_on: 'not said in the repo' }, icon: 'queue',
      },
      { id: 'flow-send#go', kind: 'step', label: 'mails · send', tags: ['entry'], pos: { x: 0, y: 0 } },
      { id: 'flow-drop#go', kind: 'step', label: 'mails · drop', tags: ['entry'], pos: { x: 0, y: 0 } },
      { id: 'routes#a', kind: 'flow', label: 'GET /a', pos: { x: 0, y: 0 } },
      { id: 'dir-api#a', kind: 'file', label: 'a.ts', pos: { x: 0, y: 0 } },
    ],
    edges: [{ from: 'system#api', to: 'system#ClickHouse', kind: 'writes', source: 'static' }],
    loops: [], machines: [], sources: {},
  },
  findings: { schema_version: 1, graph_rev: '1', rules: {}, findings: [] },
};

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('an app leads to its routes and to its folder', async ({ page }) => {
  await openMap(page, REPO);
  await expect(page.locator('#crumbs')).toContainText(/system/i);
  await box(page, 'api').focus();
  await page.keyboard.press('Enter');
  await expect.poll(async () => (await where(page)).cur).toBe('routes');
  await expect(page.locator('#crumbs')).toContainText('Flows');
  await page.locator('#tag [data-sib="dir-api"]').click();
  await expect.poll(async () => (await where(page)).cur).toBe('dir-api');
  await expect(page.locator('#crumbs')).toContainText('Folder');
});

test('the badge of an app leads to the finding, wherever in the app it is', async ({ page }) => {
  const finding = {
    id: 'wh-1', rule: 'WH001', title: 'Loop', at: 'a.ts:1', status: 'open', confidence: 'high', reach: 'entry', base_severity: 'high',
    stack: [{ graph: 'dir-api', nodes: ['dir-api#a'] }], path: [{ node: 'dir-api#a', text: 'Here' }], why: ['a loop'], marks: [],
  };
  await openMap(page, { ...REPO, findings: { ...REPO.findings, rules: { WH001: { title: 'Loop', limits: ['none'] } }, findings: [finding] } });
  await box(page, 'api').click({ position: { x: 60, y: 10 } });
  await expect(page.locator('#detail').getByRole('button', { name: 'Has a high finding. Open apps/api/' })).toBeVisible();
  await expect(page.locator('#detail').getByRole('button', { name: /^Open Web routes/ })).toBeVisible();
  await page.keyboard.press('Escape');
  await box(page, 'api').locator('.badge').click();
  await expect.poll(async () => (await where(page)).cur).toBe('dir-api');
});

test('the menu of an app names everything it opens', async ({ page }) => {
  await openMap(page, REPO);
  await box(page, 'api').click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Open apps/api/' }).click();
  await expect.poll(async () => (await where(page)).cur).toBe('dir-api');
});

test('the menu of a queue names each of its workers', async ({ page }) => {
  await openMap(page, REPO);
  await box(page, 'mails').click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Open mails · drop' }).click();
  await expect.poll(async () => (await where(page)).cur).toBe('flow-drop');
});

test('the Stack tab says what an app is built with, and what it was read from', async ({ page }) => {
  await openMap(page, REPO);
  await page.getByRole('tab', { name: 'Stack' }).click();
  await box(page, 'api').click();
  const panel = page.locator('#pStack');
  await page.getByRole('tab', { name: 'Stack' }).click();
  await expect(panel).toContainText('NestJS 11');
  await expect(panel).toContainText('A container (Dockerfile)');
  await expect(panel).toContainText('packages the code calls');
  await expect(panel).not.toContainText('sample data');
});

test("a product's name stays in one piece", async ({ page }) => {
  await openMap(page, REPO);
  await expect(box(page, 'ClickHouse').locator('text.t').first()).toHaveText('ClickHouse');
});
