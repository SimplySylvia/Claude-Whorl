// The port changed nothing: every picture, view, lens and panel looks the same as it does in the v4.28 demo.
// This goes when the design system's look replaces the demo's (PRD.md, Phase 0, step 6).
import { expect, test } from '@playwright/test';
import pixelmatch from 'pixelmatch';
import { PNG } from 'pngjs';
import { findings, graph, openDemo, openViewer } from './pages.mjs';

const LIMIT = 0.01;
const DEVICES = {
  desktop: { viewport: { width: 1440, height: 900 } },
  phone: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
};

const click = id => page => page.evaluate(i => document.getElementById(i).click(), id);
const press = key => page => page.keyboard.press(key);
const go = id => page => page.evaluate(i => { location.hash = i; }, id);

/** Each is a name and the steps from the one before. */
const pictures = graph.graphs.map(g => [g.id, [go(g.id)]]);
const lenses = ['system', 'f-checkout', 'fn-chargeCard', 'lp-charge'].flatMap(id => [
  [`${id} runtime`, [go(id), press('2')]],
  [`${id} heat`, [press('1'), click('bHeat')]],
  [`${id} modules`, [click('bHeat'), click('bMod')]],
  [`${id} findings only`, [click('bMod'), click('bOnly')]],
  [`${id} plain`, [click('bOnly')]],
]);
const details = findings.findings.map(f => [`finding ${f.id}`, [go(f.stack.at(-1).graph), page => page.evaluate(id => {
  const s = window.__whorl.S;
  s.sel = id; s.drill = true; s.itab = 'find'; s.tab = 'open';
  document.getElementById('bDiff').click();
  document.getElementById('bDiff').click();
}, f.id)]]);
const chrome = [
  ['wires', [go('system'), click('bWires')]],
  ['menu', [click('bWires'), click('bMenu')]],
  ['search', [press('Escape'), click('bSearch')]],
  ['shortcuts', [press('Escape'), click('bKeys')]],
  ['integrations', [click('dlgx'), click('bDD')]],
  ['console', [click('dlgx'), click('bCons')]],
  ['play', [click('bCons'), click('bPlay')]],
  ['play step', [press('ArrowRight')]],
];

const RUNS = {
  desktop: { pictures, lenses, details, chrome },
  phone: { pictures },
};

for (const [device, groups] of Object.entries(RUNS)) {
  for (const colorScheme of ['light', 'dark']) {
    for (const [group, shots] of Object.entries(groups)) {
      test(`${device}, ${colorScheme}: ${group}`, async ({ browser }, info) => {
        test.setTimeout(180_000);
        const open = async opener => {
          const context = await browser.newContext({ ...DEVICES[device], colorScheme, reducedMotion: 'reduce' });
          const page = await context.newPage();
          await opener(page);
          return page;
        };
        const [demo, viewer] = [await open(openDemo), await open(openViewer)];
        const off = [];
        for (const [name, steps] of shots) {
          await Promise.all([demo, viewer].map(async page => {
            for (const step of steps) {
              await step(page);
              await page.waitForTimeout(50); // let it draw: a dialog reopened in the same frame keeps its old scroll position
            }
          }));
          let a, b, diff, share;
          // A message can be leaving one page a moment before the other, so a difference has to last.
          for (let tries = 0; tries < 6 && !(share < LIMIT); tries++) {
            await demo.waitForTimeout(tries ? 700 : 350);
            [a, b] = await Promise.all([demo, viewer].map(async page =>
              PNG.sync.read(await page.screenshot({ animations: 'disabled', caret: 'hide' }))));
            diff = new PNG({ width: a.width, height: a.height });
            share = pixelmatch(a.data, b.data, diff.data, a.width, a.height) / (a.width * a.height);
          }
          if (share > 0) info.annotations.push({ type: 'difference', description: `${name}: ${(share * 100).toFixed(3)}%` });
          if (share >= LIMIT) {
            off.push(`${name}: ${(share * 100).toFixed(2)}%`);
            for (const [kind, png] of Object.entries({ demo: a, viewer: b, diff })) {
              await info.attach(`${name} ${kind}`, { body: PNG.sync.write(png), contentType: 'image/png' });
            }
          }
        }
        expect(off).toEqual([]);
      });
    }
  }
}
