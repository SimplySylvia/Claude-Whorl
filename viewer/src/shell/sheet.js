/** The sheet that holds the panels on a phone. It stops at three heights: peek, half and full. */

import { $, app } from '../core/dom.js';
import { toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { isOpen } from '../model/findings.js';
import { pickFinding } from '../panels/finding-actions.js';
import { layout, sheetHeight } from './frame.js';
import { drawTabs, showTab } from './tabs.js';

/** The drag of the sheet, or null. */
let sheetDrag = null;

/**
 * Let the sheet go to the nearest height. A flick goes one further, and a tap on the handle goes to the next.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
const endSheetDrag = e => {
  if (!sheetDrag || e.pointerId !== sheetDrag.id) return;
  $('side').classList.remove('dragging');
  const d = sheetDrag;
  sheetDrag = null;
  if (!d.moved) {
    if (d.grab && e.type === 'pointerup') setSnap(S.snap === 'peek' ? 'half' : S.snap === 'half' ? 'full' : 'peek');
    return;
  }
  const h = $('side').offsetHeight,
    v = (d.y - e.clientY) / Math.max(1, performance.now() - d.t),
    order = ['peek', 'half', 'full'];
  let s = order.map(k => ({ k, d: Math.abs(sheetHeight(k) - h) })).sort((a, b) => a.d - b.d)[0].k;
  if (Math.abs(v) > 0.6) {
    const i = order.indexOf(S.snap) + (v > 0 ? 1 : -1);
    s = order[Math.max(0, Math.min(2, i))];
  }
  setSnap(s);
};

/** Where a pull on content that is scrolled to its top began, or null. */
let pullDown = null;

/**
 * Set the sheet to a height.
 *
 * Parameters
 * ----------
 * s : string
 *     `peek`, `half` or `full`.
 * refit : boolean, optional
 *     Whether to fit the map again. By default it does.
 */
function setSnap(s, refit = true) {
  S.snap = s;
  layout(refit);
}

/** Listen to drags on the sheet's handle and tabs, and to a pull at the top of its content. */
export function initSheet() {
  $('side').addEventListener('pointerdown', e => {
    if (!S.mobile || !e.target.closest('.grab,.peekline,.itabs')) return;
    sheetDrag = {
      y: e.clientY,
      h: $('side').offsetHeight,
      t: performance.now(),
      moved: false,
      id: e.pointerId,
      grab: !!e.target.closest('.grab,.peekline'),
    };
  });
  addEventListener('pointermove', e => {
    if (!sheetDrag || e.pointerId !== sheetDrag.id) return;
    const dy = e.clientY - sheetDrag.y;
    if (!sheetDrag.moved && Math.abs(dy) > 6) {
      sheetDrag.moved = true;
      $('side').classList.add('dragging');
    }
    if (sheetDrag.moved) {
      const h = Math.max(sheetHeight('peek') - 20, Math.min(sheetHeight('full'), sheetDrag.h - dy));
      $('side').style.height = h + 'px';
      app.style.setProperty('--sh', h + 'px');
    }
  });
  addEventListener('pointerup', endSheetDrag);
  addEventListener('pointercancel', endSheetDrag);
  $('ibody').addEventListener(
    'touchstart',
    e => {
      pullDown = S.mobile && $('ibody').scrollTop <= 0 ? { y: e.touches[0].clientY } : null;
    },
    { passive: true },
  );
  $('ibody').addEventListener(
    'touchmove',
    e => {
      if (pullDown && e.touches[0].clientY - pullDown.y > 70 && $('ibody').scrollTop <= 0) {
        pullDown = null;
        setSnap(S.snap === 'full' ? 'half' : 'peek');
      }
    },
    { passive: true },
  );
}

/** Listen to swipes across the sheet: the next finding while one is open, else the next tab. */
export function initSheetSwipe() {
  const body = $('ibody');
  let st = null;
  body.addEventListener('pointerdown', e => {
    if (!S.mobile || e.pointerType !== 'touch') return;
    st = { x: e.clientX, y: e.clientY, t: performance.now() };
  });
  body.addEventListener('pointerup', e => {
    if (!st) return;
    const dx = e.clientX - st.x,
      dy = e.clientY - st.y,
      dt = performance.now() - st.t;
    st = null;
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.8 || dt > 600) return;
    if (e.target.closest('pre,.code,.wf,table,.sql')) return;
    const dir = dx < 0 ? 1 : -1;
    if (S.itab === 'find' && S.drill && S.sel) {
      const L = F.filter(isOpen),
        i = L.findIndex(f => f.id === S.sel),
        nx = L[(i + dir + L.length) % L.length];
      if (nx) {
        pickFinding(nx.id);
        toast(`${L.indexOf(nx) + 1} of ${L.length}: ${nx.title}`);
      }
      return;
    }
    const tabs = [...$('itabs').querySelectorAll('[data-itab]')].map(b => b.dataset.itab),
      i = tabs.indexOf(S.itab),
      t = tabs[i + dir];
    if (t) {
      showTab(t);
      drawTabs();
    }
  });
  body.addEventListener('pointercancel', () => {
    st = null;
  });
}
