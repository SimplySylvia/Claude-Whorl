/** The menu that hides kinds of wire. */

import { $ } from '../core/dom.js';
import { S } from '../core/state.js';
import { render } from '../map/render.js';
import { svg } from '../map/surface.js';
import { WIRE_GROUPS, wireGroup } from '../map/wires.js';
import { graphOf } from '../model/graph.js';
import { refresh } from './header.js';
import { closeMenus } from './menus.js';

/** The key to the wires, as HTML. */
const WIRE_KEY = [
  ['k-c', 'Solid', 'a call that waits for the answer'],
  ['k-a', 'Dotted', 'an event or a queue: nobody waits'],
  ['k-c', '↺ on the label', 'goes back to an earlier step: a loop or a retry'],
  ['k-r', 'Red or amber', 'closes a suspect loop, or belongs to the finding you picked'],
]
  .map(
    ([cls, name, words]) =>
      `<li><svg viewBox="0 0 44 12"><circle cx="4" cy="6" r="2.5" class="k-o ${cls}"/><path d="M7 6H40" class="${cls}"/><path d="M36 2l5 4-5 4" class="k-o ${cls}"/></svg><span><b>${name}</b> ${words}</span></li>`,
  )
  .join('');

/** Draw the menu, with how many wires of each kind are here. */
function drawWireMenu() {
  const el = $('wpop'),
    gr = graphOf(S.cur),
    cnt = {};
  gr.edges.forEach(e => {
    const w = wireGroup(e);
    cnt[w] = (cnt[w] || 0) + 1;
  });
  el.innerHTML = `<div class="wph"><b>Wires on this layer</b><button class="hb sm" id="wpx" aria-label="Close">×</button></div>${WIRE_GROUPS.map(([id, l, d]) => `<label class="wrow${cnt[id] ? '' : ' none'}"><input type="checkbox" data-wg="${id}" ${S.wHide.has(id) ? '' : 'checked'}><span class="wsw w-${id}"></span><span class="wl"><b>${l}</b><small>${d}</small></span><span class="wc">${cnt[id] || 0}</span></label>`).join('')}<details class="wkey" open><summary>How to read the wires</summary><ul>${WIRE_KEY}<li><svg viewBox="0 0 44 12"><path d="M2 6H42" class="k-c"/><path d="M10 6h.1M26 6h.1" class="k-dot"/></svg><span><b>Moving lights</b> which way things flow</span></li></ul><p>Point at any wire to see what it is.</p></details><div class="wact"><button class="hb" id="wAll">Show all</button><button class="hb" id="wOnlyF">Only wires with findings</button></div>`;
  el.querySelectorAll('[data-wg]').forEach(
    c =>
      (c.onchange = () => {
        c.checked ? S.wHide.delete(c.dataset.wg) : S.wHide.add(c.dataset.wg);
        saveWires();
      }),
  );
  $('wAll').onclick = () => {
    S.wHide.clear();
    S.wOnlyF = false;
    saveWires();
    drawWireMenu();
  };
  $('wOnlyF').onclick = () => {
    S.wOnlyF = !S.wOnlyF;
    svg.classList.toggle('wonlyf', S.wOnlyF);
    $('wOnlyF').setAttribute('aria-pressed', S.wOnlyF);
  };
  $('wOnlyF').setAttribute('aria-pressed', !!S.wOnlyF);
  $('wpx').onclick = () => toggleWireMenu(false);
}

/** Remember in this browser which kinds are hidden, and draw the map again. */
function saveWires() {
  localStorage.setItem('whorl-whide', JSON.stringify([...S.wHide]));
  $('bWires').classList.toggle('dot', S.wHide.size > 0);
  render();
  refresh();
}

/**
 * Open or close the menu.
 *
 * Parameters
 * ----------
 * on : boolean, optional
 *     Whether to open it. By default, the other way from now.
 */
export function toggleWireMenu(on) {
  const el = $('wpop');
  on = on ?? el.hidden;
  el.hidden = !on;
  $('bWires').setAttribute('aria-expanded', on);
  if (on) {
    drawWireMenu();
    const b = $('bWires').getBoundingClientRect();
    el.style.left =
      Math.max(8, Math.min(innerWidth - el.offsetWidth - 8, b.left + b.width / 2 - el.offsetWidth / 2)) + 'px';
    el.style.bottom = innerHeight - b.top + 10 + 'px';
  }
}

/** Read which kinds are hidden, and listen to the buttons and to W. */
export function initWireMenu() {
  S.wHide = new Set(JSON.parse(localStorage.getItem('whorl-whide') || '[]'));
  $('bWires').onclick = () => toggleWireMenu();
  $('bWiresM').onclick = () => {
    closeMenus();
    const el = $('wpop');
    el.hidden = false;
    drawWireMenu();
    el.style.left = '8px';
    el.style.right = '8px';
    el.style.width = 'auto';
    el.style.bottom = 'calc(var(--sh,0px) + 80px)';
    $('bWires').setAttribute('aria-expanded', true);
  };
  $('bWires').classList.toggle('dot', S.wHide.size > 0);
  document.addEventListener('keydown', e => {
    if (
      (e.key === 'w' || e.key === 'W') &&
      !e.metaKey &&
      !e.ctrlKey &&
      !/INPUT|TEXTAREA/.test(document.activeElement.tagName)
    )
      toggleWireMenu();
  });
  document.addEventListener('pointerdown', e => {
    const el = $('wpop');
    if (!el.hidden && !e.target.closest('#wpop,#bWires')) toggleWireMenu(false);
  });
}
