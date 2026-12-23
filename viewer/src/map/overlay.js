import { esc } from '../core/dom.js';
import { runtimeText } from '../core/format.js';
import { S } from '../core/state.js';
import { DATA_MAP, G, QCHIP, RT, RTE, SMFN, SMFNS, SMLOOP, SMSYS, SMW } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { hullRect } from '../layout/hulls.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { MACHINE_SHORT, machineHealth } from '../model/machines.js';
import { textWidth } from './text.js';
import { wirePath } from './wires.js';

const CHIP_FONT = '550 12.5px Urbanist';

const CHIP_FONT_FAR = '600 15px Urbanist';

function chip(x, y, txt, cls, attr) {
  if (S.far) {
    const t = /^[◆⛁]/.test(txt) ? txt[0] : txt.split(' · ')[0],
      w = Math.round(textWidth(t, CHIP_FONT_FAR) + 22);
    return `<g class="chipg farc ${cls}" ${attr}><rect x="${x}" y="${y}" width="${w}" height="20" rx="10"/><text x="${x + 11}" y="${y + 15}">${esc(t)}</text></g>`;
  }
  if (txt.length > 33) txt = txt.slice(0, 32) + '…';
  const w = Math.min(250, Math.round(textWidth(txt, CHIP_FONT) + 20));
  return `<g class="chipg ${cls}" ${attr}><rect x="${x}" y="${y}" width="${w}" height="18" rx="9"/><text x="${x + 10}" y="${y + 13}">${esc(txt)}</text></g>`;
}

export function overlay(gr) {
  let o = '';
  const gid = S.cur;
  if (gr.lens === 'state' || SMFN[gid]) {
    const r = hullRect(gr, new Set(gr.nodes.map(n => n.id)), 44);
    if (gr.lens === 'state') {
      const h = machineHealth([gid]);
      o += `<text class="smhead${h.hi ? ' bad' : ''}" x="${r.x + 14}" y="${r.y + 20}">◆ score ${gr.score || '?'} · ${gr.flags ? 'flag cluster' : 'machine'} · ${h.t}</text>`;
      for (const n of gr.nodes) {
        const p = centre(n),
          x0 = p.x - BOX_W / 2,
          y0 = p.y - BOX_H / 2;
        if (n.terminal)
          o += `<rect class="smterm" x="${x0 - 5}" y="${y0 - 5}" width="${BOX_W + 10}" height="${BOX_H + 10}" rx="26"/>`;
        if (gr.init === n.id)
          o += `<circle class="sminit" cx="${x0 - 34}" cy="${p.y}" r="6"/><path class="sminit" d="M${x0 - 27} ${p.y}h22" marker-end="url(#ar)"/>`;
      }
    }
  }
  if (S.mode === 'runtime') {
    for (const e of gr.edges) {
      const r = RTE[gid + '#' + e.f + '>' + e.t];
      if (!r) continue;
      const { d, m } = wirePath(gr, e, false);
      const w = Math.min(14, 2 + Math.log10(r + 1) * 4);
      o += `<path class="flow" d="${d}" stroke-width="${w.toFixed(1)}"/>`;
    }
  }
  for (const n of gr.nodes) {
    if (S._hide && S._hide.has(n.id)) continue;
    const p = centre(n),
      k = gid + '#' + n.id,
      x0 = p.x - BOX_W / 2;
    let below = p.y + BOX_H / 2 + 10;
    /* state machine callouts: clear of the outline and selection ring; at far zoom the ◆ in the box strip stands in for them */
    const w = !S.far && SMW[k];
    if (w) {
      const ung = w[3] === '*';
      o += chip(
        x0,
        below,
        w[3]
          ? `◆ ${MACHINE_SHORT[w[0]] || G[w[0]].title}: ${w[3] === '*' ? 'any' : w[3]} → ${w[1]}`
          : `◆ ${G[w[0]].title} → ${w[1]}`,
        'smc' + (ung ? ' ung' : ''),
        `data-csm="${w[0]}|${w[1]}" role="button" tabindex="-1" aria-label="Writes ${esc(G[w[0]].title)}: ${esc(w[3] || '')} to ${w[1]}${ung ? ', from any state' : ''}. Open the state machine."`,
      );
      below += 22;
    }
    if (!S.far && SMFNS[gid] && n === gr.nodes[0]) {
      const c = SMFN[gid][0];
      o += chip(
        x0,
        below,
        SMFNS[gid],
        'smc' + (c[2] ? ' ung' : ''),
        `data-csm="${c[0]}" role="button" tabindex="-1" aria-label="${esc(G[c[0]].title)}: ${esc(c[1])}"`,
      );
      below += 22;
    }
    if (!S.far && gid === 'system' && SMSYS[n.id]) {
      const ms = SMSYS[n.id],
        h = machineHealth(ms);
      o += chip(
        x0,
        below,
        (ms.length > 1 ? `◆ ${ms.length} state machines` : `◆ ${G[ms[0]].title}`) + ' · ' + h.t,
        'smc' + (h.hi ? ' ung' : ''),
        `data-csm="${ms.length > 1 ? 'index' : ms[0]}" role="button" tabindex="-1"`,
      );
      below += 22;
    }
    if (gr.lens === 'index' && n.child && G[n.child]) {
      const h = machineHealth([n.child]);
      o += chip(x0, below, h.t, 'smc' + (h.hi ? ' ung' : ''), `data-csm="${n.child}" role="button" tabindex="-1"`);
      below += 22;
    }
    if (SMLOOP[k]) {
      const [m, a, b] = SMLOOP[k],
        y = below + 2,
        bad = a === '*';
      o += `<g class="smmini${bad ? ' ung' : ''}" data-csm="${m}|${b}" role="button" tabindex="-1"><rect x="${x0}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 32}" y="${y + 14}" text-anchor="middle">${esc(bad ? 'any' : a)}</text><path d="M${x0 + 66} ${y + 10}h22" marker-end="url(#ar)"/><rect x="${x0 + 92}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 124}" y="${y + 14}" text-anchor="middle">${esc(b)}</text><text class="cap" x="${x0 + 162}" y="${y + 14}">◆ ${esc(MACHINE_SHORT[m] || G[m].title)}</text></g>`;
      below += 26;
    }
    /* queries */
    if ((S.mode === 'data' || S.mode === 'runtime') && QCHIP[k] && DATA_MAP) {
      const q = QCHIP[k];
      o += chip(
        x0,
        below,
        '⛁ ' + q[0],
        'qc ' + q[1],
        `data-cgo="${DATA_MAP}:${(G[DATA_MAP].nodes.find(m => m.go === gid + ':' + n.id) || { id: k.includes('Receipt') || k.includes('receipt') ? 'c-receipt' : 't-orders' }).id}"`,
      );
      below += 22;
    }
    /* runtime metrics */
    if (S.mode === 'runtime') {
      const r = RT[k];
      if (r) {
        const over = r.budget && r.p95 > r.budget;
        if (over)
          o += `<rect class="heat" x="${x0 - 6}" y="${p.y - BOX_H / 2 - 6}" width="${BOX_W + 12}" height="${BOX_H + 12}" rx="22"/>`;
        /* the metrics now live in the box's detail strip; far zoom keeps a compact pill */
        if (S.far) o += chip(x0, p.y - BOX_H / 2 - 36, runtimeText(r), 'rtc' + (over ? ' over' : ''), '');
      }
    }
  }
  return o;
}
