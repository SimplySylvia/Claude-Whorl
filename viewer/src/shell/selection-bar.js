/** The small bar above the selected box. */

import { $ } from '../core/dom.js';
import { S } from '../core/state.js';
import { centre } from '../layout/geometry.js';
import { BOX_H } from '../layout/sizes.js';
import { view } from '../map/camera.js';
import { enter } from '../map/navigate.js';
import { severityIcon } from '../map/severity.js';
import { SEVERITIES, findingsAt, severityOf } from '../model/findings.js';
import { codeOf, graphOf, kids } from '../model/graph.js';
import { drawFindings } from '../panels/findings-list.js';
import { app, safeArea } from './frame.js';
import { openBoxMenu } from './menus.js';
import { openConsole, showTab } from './tabs.js';

/** Show the bar above the selected box, or below it when there is no room, or hide it. */
export function placeSelectionBar() {
  const el = $('seltb');
  const gr = graphOf(S.cur),
    n = S.selNode && gr.nodes.find(m => m.id === S.selNode);
  if (!n || S.bare || S.play || !$('ctx').hidden || (S.mobile && S.snap !== 'peek')) {
    el.hidden = true;
    return;
  }
  const d = findingsAt(S.cur, n.id),
    hasCode = gr.layer >= 2 && !!codeOf(S.cur),
    worst = d.map(f => severityOf(f).s).sort((a, b) => SEVERITIES.indexOf(b) - SEVERITIES.indexOf(a))[0];
  const sig = [S.cur, n.id, d.length, hasCode, kids(n).length].join('|');
  if (el.dataset.sig !== sig) {
    el.dataset.sig = sig;
    el.innerHTML =
      (kids(n).length ? `<button data-sb="open">Open ›</button>` : '') +
      (d.length
        ? `<button data-sb="find">${severityIcon(worst)}${d.length} finding${d.length > 1 ? 's' : ''}</button>`
        : '') +
      (hasCode ? `<button data-sb="code">Code</button>` : '') +
      `<button data-sb="ctx">What Claude sees</button><button data-sb="more" aria-label="More actions">⋯</button>`;
  }
  el.hidden = false;
  const p = centre(n),
    W = app.clientWidth,
    w = el.offsetWidth,
    sa = safeArea();
  let x = view.x + p.x * view.k,
    y = view.y + (p.y - BOX_H / 2) * view.k - 10;
  el.style.transform = 'translate(-50%,-100%)';
  if (y - el.offsetHeight < sa.t + 60) {
    y = view.y + (p.y + BOX_H / 2) * view.k + 10;
    el.style.transform = 'translate(-50%,0)';
  }
  x = Math.max(w / 2 + 8, Math.min(W - w / 2 - 8, x));
  el.style.left = x + 'px';
  el.style.top = y + 'px';
}

/** Listen to the bar's buttons. */
export function initSelectionBar() {
  $('seltb').addEventListener('click', e => {
    const b = e.target.closest('[data-sb]');
    if (!b) return;
    const k = b.dataset.sb,
      id = S.selNode;
    if (k === 'open') enter(id);
    else if (k === 'find') {
      S.drill = false;
      showTab('find');
      drawFindings();
      $('ibody').scrollTop = 0;
    } else if (k === 'code') showTab('code');
    else if (k === 'ctx') openConsole();
    else if (k === 'more') {
      const r = b.getBoundingClientRect(),
        a = app.getBoundingClientRect();
      openBoxMenu(r.left - a.left, r.bottom - a.top + 6, id);
    }
  });
}
