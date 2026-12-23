/**
 * Nothing on the map overlaps, a layer change redraws once, and axe finds no AA failure (PRD.md, "Viewer quality
 * gates").
 */

import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { unknown } from './known.mjs';
import { box, graph, openViewer, settled, where } from './pages.mjs';

/** The two windows everything is checked in. */
const DEVICES = {
  desktop: { viewport: { width: 1440, height: 900 } },
  phone: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
};

/**
 * Find every overlap on the picture that shows. It runs inside the page.
 *
 * Returns
 * -------
 * Array<string>
 *     A line for each, naming the two things.
 */
function overlaps() {
  const { S, g, NW, NH } = window.__whorl;
  const gr = g(S.cur), world = document.getElementById('world'), out = [];
  const inv = world.getScreenCTM().inverse();
  const rect = el => {
    const b = el.getBoundingClientRect(), p = new DOMPoint(b.left, b.top).matrixTransform(inv), q = new DOMPoint(b.right, b.bottom).matrixTransform(inv);
    return { l: p.x, t: p.y, r: q.x, b: q.y };
  };
  const shown = el => { const b = el.getBoundingClientRect(), s = getComputedStyle(el); return b.width > 0 && s.visibility !== 'hidden' && +s.opacity > 0.05; };
  const meet = (a, b, slack = 0) => Math.min(a.r, b.r) - Math.max(a.l, b.l) > slack && Math.min(a.b, b.b) - Math.max(a.t, b.t) > slack;
  const crosses = (p, q, b, pad) => Math.max(p.x, q.x) > b.l - pad && Math.min(p.x, q.x) < b.r + pad && Math.max(p.y, q.y) > b.t - pad && Math.min(p.y, q.y) < b.b + pad;

  const boxes = [...world.querySelectorAll(':scope > .n')].map(el => ({ id: el.dataset.id, el, ...rect(el.querySelector('.ol')) }));
  const labels = [...world.querySelectorAll('.lab')].filter(shown).map(el => ({ name: el.textContent.trim(), ...rect(el.querySelector('rect')) }));
  const heads = [...world.querySelectorAll('.cmt:not(.col) .cmh')].filter(shown).map(el => ({ name: el.parentNode.textContent.trim(), ...rect(el) }));

  boxes.forEach((a, i) => boxes.slice(i + 1).forEach(b => { if (meet(a, b)) out.push(`box ${a.id} on box ${b.id}`); }));
  labels.forEach((a, i) => {
    labels.slice(i + 1).forEach(b => { if (meet(a, b, 1)) out.push(`label "${a.name}" on label "${b.name}"`); });
    boxes.forEach(b => { if (meet(a, b, 1)) out.push(`label "${a.name}" on box ${b.id}`); });
    heads.forEach(b => { if (meet(a, b, 1)) out.push(`label "${a.name}" on heading "${b.name}"`); });
  });
  for (const b of boxes) {
    const texts = [...b.el.querySelectorAll('text')].filter(shown).map(el => ({ name: el.textContent.trim(), ...rect(el) })).filter(t => t.name);
    // A glyph's box is taller than its ink, so only a clear overlap counts, and only sideways for text past the outline.
    texts.forEach((x, i) => {
      if (x.l < b.l - 2 || x.r > b.r + 2) out.push(`"${x.name}" runs out of box ${b.id}`);
      texts.slice(i + 1).forEach(y => { if (Math.min(x.r, y.r) - Math.max(x.l, y.l) > 2 && Math.min(x.b, y.b) - Math.max(x.t, y.t) > (x.b - x.t) * 0.45) out.push(`"${x.name}" on "${y.name}" in box ${b.id}`); });
    });
  }
  const own = (e, l) => e._lab && Math.abs(e._lab.x - (l.l + l.r) / 2) < 3 && Math.abs(e._lab.y - (l.t + l.b) / 2) < 3;
  const wires = gr.edges.filter(e => e._pts && !(S.wHide?.size)).map(e => ({ name: `${e.f}→${e.t}`, e, p: e._pts }));
  for (const w of wires) {
    for (let i = 1; i < w.p.length; i++) {
      for (const b of boxes) if (b.id !== w.e.f && b.id !== w.e.t && crosses(w.p[i - 1], w.p[i], b, -1)) out.push(`wire ${w.name} through box ${b.id}`);
      for (const l of labels) if (!own(w.e, l) && crosses(w.p[i - 1], w.p[i], l, -2)) out.push(`wire ${w.name} through label "${l.name}"`);
    }
  }
  // Parallel runs of two wires that share neither end.
  wires.forEach((a, i) => wires.slice(i + 1).forEach(b => {
    if (a.e.f === b.e.f || a.e.t === b.e.t || a.e.f === b.e.t || a.e.t === b.e.f) return;
    for (let j = 1; j < a.p.length; j++) for (let k = 1; k < b.p.length; k++) {
      const [p, q, s, u] = [a.p[j - 1], a.p[j], b.p[k - 1], b.p[k]];
      const run = (m, n) => Math.min(Math.max(p[m], q[m]), Math.max(s[m], u[m])) - Math.max(Math.min(p[m], q[m]), Math.min(s[m], u[m]));
      if (p.y === q.y && s.y === u.y && Math.abs(p.y - s.y) < 8 && run('x') > 12) out.push(`wires ${a.name} and ${b.name} run together`);
      if (p.x === q.x && s.x === u.x && Math.abs(p.x - s.x) < 8 && run('y') > 12) out.push(`wires ${a.name} and ${b.name} run together`);
    }
  }));
  // Titles, in pixels on screen. Very far out a box is a colour with a badge, not words.
  const k = world.getScreenCTM().a;
  if (!S.vfar) for (const b of boxes) {
    const px = parseFloat(getComputedStyle(b.el.querySelector('.t')).fontSize) * k;
    if (px < 7) out.push(`title of ${b.id} is ${px.toFixed(1)} px`);
  }
  return [...new Set(out)];
}

for (const [device, use] of Object.entries(DEVICES)) {
  test.describe(device, () => {
    test.use({ ...use, contextOptions: { reducedMotion: 'reduce' } });
    test('nothing overlaps but what is known, on any picture, view or zoom step', async ({ page }) => {
      test.setTimeout(90_000);
      await openViewer(page);
      const found = [];
      for (const { id, kind } of graph.graphs) {
        await page.evaluate(i => { location.hash = i; }, id);
        await page.waitForFunction(i => window.__whorl.S.cur === i, id);
        for (const view of ['logic', 'runtime']) {
          if (view === 'runtime' && ['states', 'states-index', 'data'].includes(kind)) continue;
          await page.evaluate(v => { if (window.__whorl.S.mode !== v && (v === 'runtime' || window.__whorl.S.mode === 'runtime')) window.__whorl.setMode(v); }, view);
          for (const zoom of ['fit', 0.5, 1]) {
            if (zoom !== 'fit') await page.evaluate(k => window.__whorl.zoomTo(k), zoom);
            for (const line of await page.evaluate(overlaps)) found.push(`${id}, ${view}, ${zoom}: ${line}`);
          }
        }
      }
      expect(unknown(found)).toEqual([]);
    });
  });
}

test.describe('with motion', () => {
  test.use(DEVICES.desktop);

  /** Frames in which the whole map was drawn again, while `act` ran and for a second after. */
  async function redraws(page, act) {
    await page.evaluate(() => {
      window.__draws = 0;
      window.__watch ??= new MutationObserver(list => { if (list.some(m => m.removedNodes.length)) window.__draws++; });
      window.__watch.observe(document.getElementById('world'), { childList: true });
    });
    await act();
    await page.waitForTimeout(1200);
    return page.evaluate(() => window.__draws);
  }

  test('going down or up a layer draws the map once, so it can\'t blink', async ({ page }) => {
    await openViewer(page);
    const counts = {};
    for (const [from, to] of [['pay', 'f-checkout'], ['charge', 'fn-chargeCard'], ['loop', 'lp-charge']]) {
      await box(page, from).focus();
      counts[`down to ${to}`] = await redraws(page, () => page.keyboard.press('Enter'));
      expect((await where(page)).cur).toBe(to);
    }
    for (const to of ['fn-chargeCard', 'f-checkout', 'system']) {
      counts[`up to ${to}`] = await redraws(page, () => page.locator('#bLUp').click());
      expect((await where(page)).cur).toBe(to);
    }
    expect(Object.entries(counts).filter(([, n]) => n !== 1)).toEqual([]);
  });

  test('a lens fades over the map, and the old drawing is gone after it', async ({ page }) => {
    await openViewer(page);
    for (const key of ['t', 't', 'f', 'f']) {
      expect(await redraws(page, () => page.keyboard.press(key))).toBeLessThanOrEqual(1);
      await expect(page.locator('#svg .xold')).toHaveCount(0);
    }
  });
});

/** The screens axe looks at, and how to reach each. */
const SCREENS = {
  'the system': async () => {},
  'a loop with its finding': async page => { await page.evaluate(() => { location.hash = 'lp-charge'; }); await page.keyboard.press(']'); },
  'the code': async page => { await page.evaluate(() => { location.hash = 'fn-chargeCard'; }); await page.locator('#itabs [data-itab=code]').click(); },
  'runtime and heat': async page => { await page.keyboard.press('2'); await page.keyboard.press('t'); },
  'a state machine': async page => { await page.evaluate(() => { location.hash = 'st-order'; }); },
  search: async page => { await page.keyboard.press('/'); },
  'the shortcuts': async page => { await page.keyboard.press('?'); },
};

for (const theme of ['light', 'dark']) {
  for (const [name, go] of Object.entries(SCREENS)) {
    test(`axe finds nothing new at AA: ${name}, ${theme}`, async ({ browser }) => {
      const page = await (await browser.newContext({ ...DEVICES.desktop, reducedMotion: 'reduce' })).newPage();
      await page.addInitScript(to => localStorage.setItem('whorl-theme', to), theme);
      await openViewer(page);
      await go(page);
      await settled(page);
      const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      expect(unknown(violations.flatMap(v => v.nodes.map(n => `${v.id}: ${n.target.join(' ')}`)))).toEqual([]);
    });
  }
}
