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
  const shown = gr.nodes.filter(n => !S._hide?.has(n.id));
  return (
    (gr.lens === 'state' ? machineMarks(gr) : '') +
    (S.mode === 'runtime' ? traffic(gr) : '') +
    shown.map(n => boxChips(gr, n)).join('')
  );
}

function machineMarks(gr) {
  const frame = hullRect(gr, new Set(gr.nodes.map(n => n.id)), 44),
    health = machineHealth([S.cur]);
  let out = `<text class="smhead${health.hi ? ' bad' : ''}" x="${frame.x + 14}" y="${frame.y + 20}">◆ score ${gr.score || '?'} · ${gr.flags ? 'flag cluster' : 'machine'} · ${health.t}</text>`;
  for (const n of gr.nodes) {
    const { x, y } = centre(n),
      left = x - BOX_W / 2,
      top = y - BOX_H / 2;
    if (n.terminal)
      out += `<rect class="smterm" x="${left - 5}" y="${top - 5}" width="${BOX_W + 10}" height="${BOX_H + 10}" rx="26"/>`;
    if (gr.init === n.id)
      out += `<circle class="sminit" cx="${left - 34}" cy="${y}" r="6"/><path class="sminit" d="M${left - 27} ${y}h22" marker-end="url(#ar)"/>`;
  }
  return out;
}

function traffic(gr) {
  return gr.edges
    .map(e => ({ e, rate: RTE[`${S.cur}#${e.f}>${e.t}`] }))
    .filter(({ rate }) => rate)
    .map(({ e, rate }) => {
      const width = Math.min(14, 2 + Math.log10(rate + 1) * 4);
      return `<path class="flow" d="${wirePath(gr, e).d}" stroke-width="${width.toFixed(1)}"/>`;
    })
    .join('');
}

function boxChips(gr, n) {
  const { x, y } = centre(n),
    left = x - BOX_W / 2,
    key = `${S.cur}#${n.id}`;
  let next = y + BOX_H / 2 + 10,
    out = '';
  for (const c of machineChips(gr, n)) {
    out += chip(left, next, c.text, `smc${c.bad ? ' ung' : ''}`, c.attr);
    next += 22;
  }
  if (SMLOOP[key]) {
    out += transitionChip(left, next + 2, SMLOOP[key]);
    next += 26;
  }
  if ((S.mode === 'data' || S.mode === 'runtime') && QCHIP[key] && DATA_MAP) out += queryChip(left, next, n);
  if (S.mode === 'runtime' && RT[key]) out += runtimeMarks(left, y - BOX_H / 2, RT[key]);
  return out;
}

function machineChips(gr, n) {
  const gid = S.cur,
    chips = [],
    writes = SMW[`${gid}#${n.id}`],
    owns = SMSYS[n.id],
    button = 'role="button" tabindex="-1"';
  if (!S.far && writes) {
    const [id, to, , from] = writes,
      any = from === '*';
    chips.push({
      text: from ? `◆ ${MACHINE_SHORT[id] || G[id].title}: ${any ? 'any' : from} → ${to}` : `◆ ${G[id].title} → ${to}`,
      bad: any,
      attr: `data-csm="${id}|${to}" ${button} aria-label="Writes ${esc(G[id].title)}: ${esc(from || '')} to ${to}${any ? ', from any state' : ''}. Open the state machine."`,
    });
  }
  if (!S.far && SMFNS[gid] && n === gr.nodes[0]) {
    const [id, summary, unguarded] = SMFN[gid][0];
    chips.push({
      text: SMFNS[gid],
      bad: unguarded,
      attr: `data-csm="${id}" ${button} aria-label="${esc(G[id].title)}: ${esc(summary)}"`,
    });
  }
  if (!S.far && gid === 'system' && owns) {
    const health = machineHealth(owns),
      several = owns.length > 1;
    chips.push({
      text: `◆ ${several ? `${owns.length} state machines` : G[owns[0]].title} · ${health.t}`,
      bad: health.hi,
      attr: `data-csm="${several ? 'index' : owns[0]}" ${button}`,
    });
  }
  if (gr.lens === 'index' && G[n.child]) {
    const health = machineHealth([n.child]);
    chips.push({ text: health.t, bad: health.hi, attr: `data-csm="${n.child}" ${button}` });
  }
  return chips;
}

function transitionChip(x0, y, [m, a, b]) {
  const bad = a === '*';
  return `<g class="smmini${bad ? ' ung' : ''}" data-csm="${m}|${b}" role="button" tabindex="-1"><rect x="${x0}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 32}" y="${y + 14}" text-anchor="middle">${esc(bad ? 'any' : a)}</text><path d="M${x0 + 66} ${y + 10}h22" marker-end="url(#ar)"/><rect x="${x0 + 92}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 124}" y="${y + 14}" text-anchor="middle">${esc(b)}</text><text class="cap" x="${x0 + 162}" y="${y + 14}">◆ ${esc(MACHINE_SHORT[m] || G[m].title)}</text></g>`;
}

function queryChip(x, y, n) {
  const key = `${S.cur}#${n.id}`,
    [text, severity] = QCHIP[key],
    table = G[DATA_MAP].nodes.find(m => m.go === `${S.cur}:${n.id}`)?.id;
  return chip(
    x,
    y,
    `⛁ ${text}`,
    `qc ${severity}`,
    `data-cgo="${DATA_MAP}:${table ?? (/receipt/i.test(key) ? 'c-receipt' : 't-orders')}"`,
  );
}

function runtimeMarks(left, top, r) {
  const over = r.budget && r.p95 > r.budget,
    glow = `<rect class="heat" x="${left - 6}" y="${top - 6}" width="${BOX_W + 12}" height="${BOX_H + 12}" rx="22"/>`;
  return (over ? glow : '') + (S.far ? chip(left, top - 36, runtimeText(r), `rtc${over ? ' over' : ''}`, '') : '');
}
