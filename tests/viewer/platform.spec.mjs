/** The layer above the apps: the way up to it, the way from a part to its app, and what it says about a part. */

import { expect, test } from '@playwright/test';
import { box, openMap, where } from './pages.mjs';

/**
 * Make a map of an app that is deployed.
 *
 * Parameters
 * ----------
 * several : boolean
 *     Whether it is deployed in two ways.
 *
 * Returns
 * -------
 * Object
 *     `graph` and `findings`.
 */
const deployed = several => ({
  graph: {
    schema_version: 1, graph_rev: '1', app: { name: 'shop' },
    graphs: [
      { id: 'system', title: 'shop', layer: 'L0', kind: 'system' },
      { id: 'fn-a', title: 'pay()', layer: 'L2', kind: 'function' },
      ...(several ? [{ id: 'platforms', title: 'Where it runs', layer: 'platform', kind: 'platform' }] : []),
      {
        id: 'platform-1', title: 'Terraform · infra', layer: 'platform', kind: 'platform',
        regions: [{ id: 'app', title: 'Private · app', nodes: ['platform-1#shop-api', 'platform-1#mystery'], tint: 'slate', source: 'subnets' }],
      },
    ],
    nodes: [
      {
        id: 'system#api', kind: 'service', label: 'api', pos: { x: 0, y: 0 }, opens: ['fn-a'], icon: 'gate',
        repo: { name: 'shop', path: 'apps/api/', manifest: 'package.json' }, tech: { language: 'node', stack: [], runs_on: 'ECS service' },
      },
      { id: 'fn-a#go', kind: 'step', label: 'pay()', pos: { x: 0, y: 0 } },
      ...(several ? [
        { id: 'platforms#infra', kind: 'resource', label: 'infra', pos: { x: 0, y: 0 }, icon: 'box', opens: ['platform-1'] },
      ] : []),
      {
        id: 'platform-1#shop-api', kind: 'service', label: 'api', sub: 'ECS service', pos: { x: 0, y: 0 }, icon: 'server', same_as: 'system#api',
        resource: {
          sort: 'service', about: 'ECS service', name: 'shop-api', at: 'infra/main.tf:3', why: 'the image is called api',
          says: [{ about: 'Memory', says: '512', at: 'infra/main.tf:9' }], programs: [{ ports: [4000], settings: ['REDIS_URL'], secrets: ['STRIPE_KEY'] }],
        },
      },
      {
        id: 'platform-1#mystery', kind: 'service', label: 'mystery', pos: { x: 0, y: 1 },
        resource: { sort: 'service', about: 'ECS service', says: [], unmatched: true },
      },
      {
        id: 'platform-1#ledger', kind: 'service', label: 'ledger', pos: { x: 0, y: 2 },
        resource: { sort: 'service', about: 'ECS service', says: [], why: 'the image is called ledger', unread: 'src/ledger/' },
      },
      { id: 'platform-1#db', kind: 'db', label: 'orders', pos: { x: 1, y: 0 }, resource: { sort: 'database', about: 'RDS', says: [] } },
    ],
    edges: [{ from: 'platform-1#shop-api', to: 'platform-1#db', kind: 'call', source: 'static' }],
    loops: [], machines: [], sources: {},
  },
  findings: {
    schema_version: 1, graph_rev: '1', rules: { WH001: { title: 'Loop' } },
    findings: [{
      id: 'wh-1', rule: 'WH001', title: 'Loop', at: 'a.ts:1', status: 'open', confidence: 'high', reach: 'entry', base_severity: 'high', severity: 'high',
      stack: [{ graph: 'fn-a', nodes: ['fn-a#go'] }], path: [{ node: 'fn-a#go', text: 'pay()' }], why: ['x'], marks: [],
    }],
  },
});

test.use({ viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: 'reduce' } });

test('the map opens on System, and Platform is one step up', async ({ page }) => {
  await openMap(page, deployed(false));
  await expect(page.locator('#vsegc')).toContainText('layer 2 of 5');
  await page.keyboard.press('Escape');
  await expect.poll(async () => (await where(page)).cur).toBe('platform-1');
  await expect(page.locator('#vsegc')).toContainText('layer 1 of 5');
  await expect(page.locator('#bLUp')).toBeDisabled();
});

test('a part leads to its app, and the way up leads back', async ({ page }) => {
  await openMap(page, deployed(true), { hash: '#platform-1' });
  await box(page, 'shop-api').focus();
  await page.keyboard.press('Enter');
  await expect.poll(async () => (await where(page)).selNode).toBe('api');
  expect((await where(page)).trail).toEqual(['system']);
  await page.locator('#bLUp').click();
  await expect.poll(async () => (await where(page)).trail).toEqual(['platforms', 'platform-1']);
  await page.locator('#bLUp').click();
  await expect.poll(async () => (await where(page)).cur).toBe('platforms');
});

test('a part says what the files say, where, and which app it runs', async ({ page }) => {
  await openMap(page, deployed(false), { hash: '#platform-1' });
  await box(page, 'shop-api').click();
  const facts = page.locator('#detail');
  await expect(facts).toContainText('512 infra/main.tf:9');
  await expect(facts).toContainText('api, since the image is called api');
  await expect(facts).toContainText('STRIPE_KEY');
  await box(page, 'mystery').click();
  await expect(facts).toContainText('No app on this map is known to run here');
  await box(page, 'ledger').click();
  await expect(facts).toContainText('It runs src/ledger/, since the image is called ledger. That');
});

test('the findings of an app show on what runs it, and on nothing else', async ({ page }) => {
  await openMap(page, deployed(true), { hash: '#platform-1' });
  await expect(page.locator('#world .badge')).toHaveCount(1);
  await expect(box(page, 'shop-api').locator('.badge')).toContainText('1');
  await page.keyboard.press('Escape');
  await expect.poll(async () => (await where(page)).cur).toBe('platforms');
  await expect(page.locator('#world .badge')).toHaveCount(0);
});
