import { $, esc } from './env.js';
import {
  CL,
  S,
  SEVS,
  SN,
  cycles,
  defaultTrail,
  direct,
  fromFor,
  g,
  isOpen,
  kids,
  nodeRoll,
  parentsOf,
  sevOf,
  status,
  visible,
  witness,
} from './state.js';
import { BLAST, F, G, LAYERS, REPO, RT, RTE, SMSYS, SMW, SYSICO, SYSLOGO, TECH } from './data/index.js';
import { LOGO } from './logos.js';
import { LW, SPACE, along, layoutGraph, pathD } from './layout.js';
import { HM_T, healthOf, heatEdge, heatLayer, hring } from './heat.js';
import { edgeX, fms, frps, fxX, nodeX, overlay, syncMode } from './views.js';
import { miniVP, ui } from './chrome.js';
import { insets, navUpdate } from './shell.js';

/* ================= MAP DRAWING ================= */
export const svg = $('svg'),
  world = $('world'),
  fx = $('fx');
export const CW = 256,
  RH = 140,
  NW = 200,
  NH = 108,
  HB = 28;
export let view = { k: 1, x: 0, y: 0 },
  fitV = { k: 1, x: 0, y: 0 },
  busy = false,
  calm = 0;
export const P = n => n._p || { x: n.x * CW + NW / 2, y: n.y * RH + NH / 2 };
/* system-layer icons (generic pictograms, 24-unit grid, drawn as strokes) and the tech stack of each system (sample data) */
export const ICO = {
  browser: 'M3 5h18v14H3zM3 9h18M6 7h.01M8.5 7h.01',
  gate: 'M3 12h5M16 12h5M10 6l-3 6 3 6M14 6l3 6-3 6',
  key: 'M8 15a4 4 0 1 1 2.8-6.8L20 9v3h-2v2h-2v2h-3.2A4 4 0 0 1 8 15zM7 12h.01',
  cart: 'M3 4h2l2.4 10h10L20 7H6.2M9 19h.01M17 19h.01',
  card: 'M3 6h18v12H3zM3 10h18M7 15h4',
  ext: 'M14 4h6v6M20 4l-8 8M18 14v5H5V6h5',
  queue: 'M4 6h16M4 12h16M4 18h10M18 16l2 2-2 2',
  cog: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2',
  db: 'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2',
  box: 'M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10',
  bolt: 'M13 2L4 14h7l-1 8 9-12h-7z',
  pct: 'M19 5L5 19M7 5a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 15a2 2 0 1 0 0 4 2 2 0 0 0 0-4z',
  mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
  bucket: 'M4 6h16l-2 14H6zM4 6c0-1.1 3.6-2 8-2s8 .9 8 2',
  gauge: 'M4 16a8 8 0 1 1 16 0M12 16l4-5M8 20h8',
  bell: 'M6 16V11a6 6 0 1 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0',
};
export const LANG = {
  ts: ['TypeScript', '#3178c6'],
  node: ['Node.js', '#5fa04e'],
  go: ['Go', '#00add8'],
  py: ['Python', '#3776ab'],
  pg: ['PostgreSQL', '#4169e1'],
  redis: ['Redis', '#dc382d'],
  ext: ['External', '#8b95a1'],
};
export const techOf = (gid, n) => (gid === 'system' ? TECH[n.id] : null),
  icoOf = (gid, n) =>
    gid === 'system' && SYSICO[n.id] ? ICO[SYSICO[n.id]] : n.kind === 'db' || n.kind === 'table' ? ICO.db : null;
export const LANGLOGO = {
  ts: 'typescript',
  node: 'nodedotjs',
  go: 'go',
  py: 'python',
  pg: 'postgresql',
  redis: 'redis',
};
const LOGOK = [
  [/^React/, 'react'],
  [/^TypeScript/, 'typescript'],
  [/^Vite/, 'vite'],
  [/^TanStack/, 'reactquery'],
  [/^Node/, 'nodedotjs'],
  [/^Express/, 'express'],
  [/^zod/, 'zod'],
  [/^Go /, 'go'],
  [/^JWT/, 'jsonwebtokens'],
  [/Redis|ioredis/, 'redis'],
  [/^Fastify/, 'fastify'],
  [/^Prisma/, 'prisma'],
  [/^NestJS/, 'nestjs'],
  [/stripe|^Payments/i, 'stripe'],
  [/^PostgreSQL/, 'postgresql'],
  [/^Python/, 'python'],
  [/^Celery/, 'celery'],
  [/^Jinja/, 'jinja'],
  [/^axios/, 'axios'],
  [/^FastAPI/, 'fastapi'],
];
export const logoOf = t => {
  for (const [r, sl] of LOGOK) if (r.test(t)) return sl;
  return null;
};
export const sysOf = gid => {
  if (gid === 'system') return [];
  const out = [],
    seen = new Set(),
    st = [gid];
  while (st.length) {
    const id = st.shift();
    if (seen.has(id)) continue;
    seen.add(id);
    for (const p of parentsOf[id] || []) {
      if (p.g === 'system') {
        if (!out.includes(p.n)) out.push(p.n);
      } else st.push(p.g);
    }
  }
  return out;
};
const darkHex = h => {
  const v = parseInt(h, 16);
  return 0.2126 * (v >> 16) + 0.7152 * ((v >> 8) & 255) + 0.0722 * (v & 255) < 70;
};
function logo(sl, cx, cy, sz) {
  const L = LOGO[sl];
  if (!L) return '';
  return `<path class="lgo${darkHex(L[1]) ? ' dk' : ''}" style="--b:#${L[1]}" d="${L[2]}" transform="translate(${(cx - sz / 2).toFixed(1)} ${(cy - sz / 2).toFixed(1)}) scale(${(sz / 24).toFixed(3)})"/>`;
}
/* a logo on a light tile, so brand colours keep their contrast on any title bar or theme */
function logoTile(sl, cx, cy, sz, round) {
  const t = sz * 1.42;
  return `<g class="lt"><rect class="ltile" x="${(cx - t / 2).toFixed(1)}" y="${(cy - t / 2).toFixed(1)}" width="${t.toFixed(1)}" height="${t.toFixed(1)}" rx="${round ? t / 2 : t * 0.24}"/>${logo(sl, cx, cy, sz)}</g>`;
}
/* the same mark in HTML panels */
export const logoTag = (sl, cls = '') => {
  const L = LOGO[sl];
  return L
    ? `<span class="lgt${darkHex(L[1]) ? ' dk' : ''} ${cls}" title="${esc(L[0])}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${L[2]}" style="fill:#${L[1]}"/></svg></span>`
    : '';
};
const boxLogo = (gid, n) => (gid === 'system' ? SYSLOGO[n.id] : null);
function icon(d, cx, cy, sz, cls = 'ico') {
  const s = sz / 24;
  return `<path class="${cls}" d="${d}" transform="translate(${(cx - sz / 2).toFixed(1)} ${(cy - sz / 2).toFixed(1)}) scale(${s.toFixed(3)})"/>`;
}
const GLY = {
  entry: '▶',
  emit: '⇢',
  state: '◆',
  timer: '◷',
  wait: '‖',
  exit: '↩',
  fn: 'ƒ',
  loop: '↻',
  ext: '⇄',
  queue: '≡',
  table: '⛁',
};
/* node kinds → colour family + badge (Blueprint-style title bars, in our own palette) */
export const KC = n =>
  n.kind === 'entry'
    ? 'entry'
    : n.kind === 'loop'
      ? 'loop'
      : n.kind === 'state'
        ? 'state'
        : n.kind === 'db' || n.kind === 'table'
          ? 'db'
          : n.kind === 'queue' || n.kind === 'emit'
            ? 'async'
            : n.kind === 'ext'
              ? 'ext'
              : n.kind === 'timer' || n.kind === 'wait'
                ? 'timer'
                : n.io
                  ? 'io'
                  : 'fn';
const KB = (n, gr) =>
  ({
    table: 'TABLE',
    entry: 'ENTRY',
    loop: 'LOOP',
    state: 'STATE',
    db: n.kind === 'table' ? 'TABLE' : 'DB',
    queue: 'QUEUE',
    emit: 'EVENT',
    ext: n.traceOnly ? 'TRACE' : 'EXT',
    timer: 'TIMER',
    wait: 'WAIT',
    exit: /^enter/.test(n.label) ? 'ENTER' : 'EXIT',
    fn: 'FN',
  })[n.kind] || (n.io ? 'I/O' : gr && gr.layer === 0 ? 'SERVICE' : gr && gr.layer === 3 ? 'STEP' : 'STEP');
function oct(cx, cy, r) {
  let p = [];
  for (let k = 0; k < 8; k++) {
    const a = Math.PI / 8 + (k * Math.PI) / 4;
    p.push((cx + r * Math.cos(a)).toFixed(1) + ',' + (cy + r * Math.sin(a)).toFixed(1));
  }
  return p.join(' ');
}
export function sevShape(s, cx, cy, r = 11) {
  if (s === 'high')
    return `<polygon points="${oct(cx, cy, r)}" fill="var(--red)" stroke="var(--board)" stroke-width="2"/>`;
  if (s === 'med')
    return `<polygon points="${cx},${cy - r - 1} ${cx + r + 1},${cy + r - 2} ${cx - r - 1},${cy + r - 2}" fill="var(--amber)" stroke="var(--board)" stroke-width="2"/>`;
  return `<circle cx="${cx}" cy="${cy}" r="${r - 1}" fill="var(--ok)" stroke="var(--board)" stroke-width="2"/>`;
}
export const sevIcon = s =>
  `<svg class="sev" viewBox="0 0 28 28" aria-hidden="true">${sevShape(s, 14, 14, 11)}${s === 'high' ? '<text x="14" y="18.5" text-anchor="middle" font-size="13" font-weight="700" fill="#fff" stroke="none">!</text>' : ''}</svg>`;
export function edgeGeom(gr, e, back) {
  if (!e._pts) {
    layoutGraph(gr, S.cur);
  }
  const pts = e._pts,
    lab = e._lab;
  if (!pts) return { d: '', m: { x: 0, y: 0 }, pts: [] };
  return { d: pathD(pts), m: lab ? { x: lab.x, y: lab.y } : along(pts, 0.5), pts, lab };
}
export function backSet(gr) {
  const order = {};
  let i = 0;
  const adj = {};
  gr.nodes.forEach(n => (adj[n.id] = []));
  gr.edges.forEach(e => adj[e.f].push(e));
  const roots = [...gr.nodes].sort((a, b) => a.x - b.x || a.y - b.y),
    st = {},
    out = new Set();
  const dfs = v => {
    st[v] = 1;
    order[v] = i++;
    for (const e of adj[v]) {
      if (st[e.t] === 1) out.add(e);
      else if (!st[e.t]) dfs(e.t);
    }
    st[v] = 2;
  };
  roots.forEach(r => {
    if (!st[r.id]) dfs(r.id);
  });
  gr.edges.forEach(e => {
    if (['back', 'retry', 'continue'].includes(e.k)) out.add(e);
  });
  return out;
}
/* corner radius of a box card, shared by nodeShape and drawFx so every ring and overlay stays concentric with it */
function nodeRx(n) {
  return n.kind === 'state' ? 18 : n.kind === 'loop' ? 14 : 8;
}
/* concentric radii: the title band is inset i inside the card, so its corners use rx - i (i = 1.5 is far below rx/2, plain
   subtraction); the selection ring sits 6 px outside, so it uses rx + 6. dbShape keeps its own geometry (cylinder). */
function nodeShape(n, p, cls) {
  const x = p.x - NW / 2,
    y = p.y - NH / 2;
  if (n.kind === 'db' || n.kind === 'table') return dbShape(x, y);
  const rx = nodeRx(n),
    i = 1.5,
    h = S.far ? NH - 2 * i : HB;
  const r2 = rx - i,
    fy = y + NH - 40,
    band = S.far
      ? `<rect class="hd" x="${x + i}" y="${y + i}" width="${NW - 2 * i}" height="${NH - 2 * i}" rx="${r2}"/><rect class="sheen" x="${x + i}" y="${y + i}" width="${NW - 2 * i}" height="${NH - 2 * i}" rx="${r2}"/><path class="foot" d="M${x + i} ${fy}H${x + NW - i}V${y + NH - i - r2}a${r2} ${r2} 0 0 1 ${-r2} ${r2}H${x + i + r2}a${r2} ${r2} 0 0 1 ${-r2} ${-r2}z"/><path class="hilite" d="M${x + i + r2} ${y + i + 0.75}H${x + NW - i - r2}"/>`
      : `<path class="hd" d="M${x + i} ${y + i + rx}a${rx - i} ${rx - i} 0 0 1 ${rx - i} ${-(rx - i)}h${NW - 2 * rx}a${rx - i} ${rx - i} 0 0 1 ${rx - i} ${rx - i}V${y + i + h}${S.far ? `a${rx - i} ${rx - i} 0 0 1 ${-(rx - i)} ${rx - i}h${-(NW - 2 * rx)}a${rx - i} ${rx - i} 0 0 1 ${-(rx - i)} ${-(rx - i)}` : `H${x + i}`}z"/>`;
  const inner = '';
  return `<rect class="shd" x="${x + 1}" y="${y + 4}" width="${NW - 2}" height="${NH}" rx="${rx}"/><rect class="body" x="${x}" y="${y}" width="${NW}" height="${NH}" rx="${rx}"/>${band}${inner}<rect class="ol" x="${x}" y="${y}" width="${NW}" height="${NH}" rx="${rx}"/><rect class="selr" x="${x - 6}" y="${y - 6}" width="${NW + 12}" height="${NH + 12}" rx="${rx + 6}"/>`;
}
/* one outline layer drawn after the title band, so nothing ever covers its bottom or sides; severity is a solid colour, dashes are kept for external / trace-only boxes only */
/* database: a real cylinder. The lid is its own ellipse in the kind colour, and the title sits on the drum below the lid, so nothing hides the shape */
function dbShape(x, y) {
  const R = NW / 2,
    ry = 11,
    cx = x + R,
    d = `M${x} ${y + ry}a${R} ${ry} 0 0 1 ${NW} 0v${NH - 2 * ry}a${R} ${ry} 0 0 1 ${-NW} 0z`;
  return `<path class="shd" transform="translate(0 4)" d="${d}"/><path class="body" d="${d}"/>${S.far ? `<path class="sheen" d="${d}"/>` : ''}<ellipse class="hd lid" cx="${cx}" cy="${y + ry}" rx="${R - 1}" ry="${ry - 1}"/><ellipse class="lidhi" cx="${cx}" cy="${y + ry - 2}" rx="${R * 0.62}" ry="${ry * 0.42}"/><path class="ol" d="${d}M${x} ${y + ry}a${R} ${ry} 0 0 0 ${NW} 0"/><rect class="selr" x="${x - 5}" y="${y - 5}" width="${NW + 10}" height="${NH + 10}" rx="14"/>`;
}
/* split a title over two lines at word, camelCase, slash or bracket boundaries; the second line ends in … only if it must */
function wrapN(t, caps) {
  const parts = t.split(/(?<=[\s\/·.])|(?=[A-Z(][a-z(])(?<=[a-z])|(?=\()/).filter(Boolean),
    out = [];
  let li = 0,
    cur = '';
  for (let w of parts) {
    while (li < caps.length) {
      const cap = caps[li];
      if ((cur + w).trimEnd().length <= cap) {
        cur += w;
        break;
      }
      if (!cur.trim()) {
        cur = w.slice(0, cap - 1) + '-';
        w = w.slice(cap - 1);
        out.push(cur);
        cur = '';
        li++;
        continue;
      }
      out.push(cur.trimEnd());
      cur = '';
      w = w.trimStart();
      li++;
    }
    if (li >= caps.length) break;
  }
  if (li < caps.length && cur.trim()) out.push(cur.trimEnd());
  const used = out.join('').replace(/\s|-$/g, '').length,
    full = t.replace(/\s/g, '').length;
  if (used < full && out.length) {
    const L = out.length - 1,
      cap = caps[L];
    out[L] = (out[L].length >= cap ? out[L].slice(0, cap - 1) : out[L]) + '…';
  }
  return out;
}
function wrap2(t, c1, c2) {
  const r = wrapN(t, [c1, c2]);
  return [r[0] || '', r[1] || ''];
}
/* the detail strip: kind first, then what the box does, in priority order, while it fits */
/* modules: folders on Flow/Function layers; on the System layer the repo each service lives in (the indexer reads several repos) */
function modOf(gid, n) {
  return gid === 'system'
    ? REPO[n.id]
      ? REPO[n.id][0]
      : TECH[n.id] && TECH[n.id].l === 'ext'
        ? 'external'
        : null
    : n.mod || null;
}
function modsOf(gid, gr) {
  const by = {};
  gr.nodes.forEach(n => {
    const m = modOf(gid, n);
    if (m) (by[m] = by[m] || []).push(n.id);
  });
  const names = Object.keys(by).sort();
  return {
    list: names.map((name, i) => ({ name, ids: by[name], c: i % 8 })),
    of: Object.fromEntries(names.flatMap((nm, i) => by[nm].map(id => [id, i % 8]))),
  };
}
/* hover text for each chip on a box: title|detail */
function chipTip(t, cl, n, gr) {
  t = String(t).trim();
  if (/^hm/.test(cl))
    return `Health ${t} of 100|From p95 against budget, error rate, queue lag and open findings in and beneath this box.`;
  if (cl === 'kind') return `${t[0] + t.slice(1).toLowerCase()} box|What kind of code this box stands for.`;
  if (/^mchip/.test(cl))
    return `Module ${t}|${S.cur === 'system' ? 'The repo this service lives in.' : 'The folder this code lives in.'}`;
  if (cl === 'nw') return 'New on this branch|This box has a finding that is not on main.';
  if (cl === 'br') return 'Touched by this branch|The branch changes code in or beneath this box.';
  if (/^⚑/.test(t)) return `Finding ${t.slice(2)}|Open the box's findings in the panel to read it.`;
  if (t === '↻ loop') return 'Part of a loop|A wire from this box leads back into the same loop.';
  if (/inside$/.test(t)) return `${t.replace('▸ ', '')}|Open the box to go one layer down.`;
  if (cl === 'io') return `Wires: ${t}|Calls into and out of this box on this layer.`;
  if (cl === 'bad' || cl === 'warn' || /p95|rps|err/.test(t))
    return `Runtime: ${t}|From Datadog, production, last 24 hours.`;
  return t;
}
/* chip widths from the real font, so text never runs past its pill */
const textW = (() => {
  const cv = document.createElement('canvas').getContext('2d'),
    m = {};
  return (t, f) => {
    const k = f + '|' + t;
    if (m[k] == null) {
      cv.font = f;
      m[k] = cv.measureText(t).width;
    }
    return m[k];
  };
})();
/* wire groups the person can show or hide (v4.20) */
export const WG = [
  ['calls', 'Calls', 'Direct calls and HTTP requests'],
  ['events', 'Events and queues', 'emits, subscribes and async hand-offs'],
  ['data', 'Data', 'Reads and writes to tables and stores'],
  ['loops', 'Loops and retries', 'Back edges, retries and continues'],
  ['traces', 'Seen in traces', 'Runtime-only connections from Datadog'],
];
export function wireGroup(e) {
  if (e.trace) return 'traces';
  const k = e.k || 'call';
  return ['async', 'emits', 'subscribes'].includes(k)
    ? 'events'
    : ['reads', 'writes'].includes(k)
      ? 'data'
      : ['back', 'retry', 'continue'].includes(k)
        ? 'loops'
        : 'calls';
}
/* hover text for each wire: what the line style means */
const WK = {
  call: ['Call', 'Solid line, filled arrow: one box calls the other and waits for the answer.'],
  http: ['HTTP request', 'Double line, filled arrow: a call over the network to another service.'],
  async: ['Async hand-off', 'Dotted line, open arrow: work is handed off and nobody waits for it.'],
  emits: ['Emits an event', 'Dotted line, open arrow: an event or queue message is published.'],
  subscribes: ['Subscribes', 'Dotted line, open arrow: this box listens for those events.'],
  reads: ['Reads data', 'Line into a table or store: a read.'],
  writes: ['Writes data', 'Line into a table or store: a write.'],
  effect: ['Side effect', 'Dashed line: a side effect, such as a React effect running again.'],
  back: ['Loops back', 'Dashed line marked with a loop arrow: control goes back to an earlier step.'],
  retry: ['Retry', 'Dashed line marked with a loop arrow: the step runs again after a failure.'],
  continue: ['Continue', 'Dashed line: the loop goes round again.'],
};
function wireTip(gr, e, k) {
  const nm = id => {
    const n = gr.nodes.find(q => q.id === id);
    return n ? n.label : id;
  };
  const w = e.trace
    ? ['Seen in traces', 'Violet dashed line: a connection only seen in Datadog traces, not in the code.']
    : WK[k] || WK.call;
  return `${w[0]}: ${nm(e.f)} → ${nm(e.t)}${e.l ? ' (' + e.l + ')' : ''}|${w[1]}`;
}
function detailStrip(n, gr, x, y, wmax, isNew) {
  const gid = S.cur,
    k = gid + '#' + n.id,
    c = [[KB(n, gr), 'kind']];
  if (S.mod) {
    const m = modOf(gid, n);
    if (m) c[0] = [m, 'mchip m' + ((S._mods && S._mods.of[n.id]) ?? 0)];
  }
  if (isNew) c.push(['NEW', 'nw']);
  if (S._bl && S._bl.has(n.id)) c.push(['⑂', 'br']);
  if (S.heat) {
    const h = healthOf(gid, n);
    c.splice(1, 0, ['  ' + h.score, 'hm hm' + h.b, h]);
  }
  if (S.mode === 'runtime' && RT[k]) {
    const r = RT[k],
      over = r.budget && r.p95 > r.budget;
    c.push([
      r.note && !r.rps ? r.note : 'p95 ' + fms(r.p95) + (over ? ' · ' + Math.round(r.p95 / r.budget) + '×' : ''),
      over ? 'bad' : '',
    ]);
    if (r.rps) c.push([frps(r.rps), '']);
    if (r.err >= 0.5) c.push([r.err + '% err', r.err >= 2 ? 'bad' : 'warn']);
  } else {
    const fs = direct(gid, n.id);
    if (fs.length && !kids(n).length) {
      const f = fs.slice().sort((a, b) => SEVS.indexOf(sevOf(b).s) - SEVS.indexOf(sevOf(a).s))[0];
      c.push(['⚑ ' + f.rule + (fs.length > 1 ? ' +' + (fs.length - 1) : ''), sevOf(f).s === 'high' ? 'bad' : 'warn']);
    }
    if (gr.edges.some(e => (e.f === n.id || e.t === n.id) && ['back', 'retry', 'continue'].includes(e.k)))
      c.push(['↻ loop', '']);
    if (kids(n).length) {
      const kg = G[kids(n)[0]];
      if (kg && kg.nodes) c.push(['▸ ' + kg.nodes.length + ' inside', '']);
    }
    const ni = gr.edges.filter(e => e.t === n.id && e.f !== n.id).length,
      no = gr.edges.filter(e => e.f === n.id && e.t !== n.id).length;
    if (ni || no) c.push([`${ni} in · ${no} out`, 'io']);
  }
  let o = '',
    cx = x;
  for (const [t, cl, hh] of c) {
    const w = Math.round(textW(t, '600 12px Inter,sans-serif') * (cl === 'kind' ? 1.12 : 1) + 18);
    if (cx + w > x + wmax) break;
    const tip = chipTip(t, cl, n, gr);
    if (/^mchip/.test(cl)) {
      const w2 = Math.round(textW(t, '600 12px Inter,sans-serif') + 30);
      if (cx + w2 > x + wmax) break;
      o += `<g class="dc ${cl}" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w2}" height="20" rx="10"/><circle class="mdot" cx="${cx + 11}" cy="${y - 4}" r="4"/><text x="${cx + 19}" y="${y}">${esc(t)}</text></g>`;
      cx += w2 + 7;
      continue;
    }
    o += hh
      ? `<g class="dc ${cl} hrc" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w}" height="20" rx="10"/>${hring(cx + 10, y - 4, 5, hh)}<text x="${cx + w / 2 + 6}" y="${y}" text-anchor="middle">${esc(t.trim())}</text></g>`
      : `<g class="dc${cl ? ' ' + cl : ''}" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w}" height="20" rx="10"/><text x="${cx + w / 2}" y="${y}" text-anchor="middle">${esc(t)}</text></g>`;
    cx += w + 7;
  }
  return `<g class="kb">${o}</g>`;
}
/* zoomed out, the box keeps its key facts as large icon chips: findings by severity, runtime, loop, state, depth */
function farStrip(n, gr, x, y, wmax, isNew) {
  const gid = S.cur,
    k = gid + '#' + n.id,
    c = [];
  let hi = 0,
    md = 0;
  if (kids(n).length) {
    const r = nodeRoll(n);
    hi = r.high || 0;
    md = r.med || 0;
  } else
    direct(gid, n.id).forEach(f => {
      sevOf(f).s === 'high' ? hi++ : md++;
    });
  if (hi) c.push(['high', String(hi)]);
  if (md) c.push(['med', String(md)]);
  if (isNew) c.push(['nw', 'NEW']);
  if (S._bl && S._bl.has(n.id)) c.push(['br', '⑂']);
  if (S.heat) {
    const h = healthOf(gid, n);
    c.unshift(['hm hm' + h.b, '  ' + h.score, h]);
  }
  if (S.mode === 'runtime' && RT[k]) {
    const r = RT[k],
      over = r.budget && r.p95 > r.budget;
    if (r.p95 != null && !(r.note && !r.rps)) c.push([over ? 'bad' : '', fms(r.p95)]);
  }
  if (gr.edges.some(e => (e.f === n.id || e.t === n.id) && ['back', 'retry', 'continue'].includes(e.k)))
    c.push(['', '↻']);
  if (SMW[k] || (gid === 'system' && typeof SMSYS !== 'undefined' && SMSYS[n.id])) c.push(['sm', '◆']);
  if (kids(n).length) {
    const kg = G[kids(n)[0]];
    if (kg && kg.nodes) c.push(['', '▸' + kg.nodes.length]);
  }
  {
    const tc = techOf(gid, n);
    if (tc) c.push(['tech', tc.s[0].split(' · ')[0].replace(/ \d.*$/, '')]);
    else if (!c.length) c.push(['kind', KB(n, gr)]);
  }
  let o = '',
    cx = x;
  for (const [cl, t, hh] of c) {
    const sev = cl === 'high' || cl === 'med',
      tl = cl === 'tech' && logoOf(t),
      w = Math.round(
        textW(t, cl === 'kind' ? '700 15px Inter,sans-serif' : '700 17px Inter,sans-serif') *
          (cl === 'kind' ? 1.08 : 1) +
          (sev ? 34 : tl ? 38 : 20),
      );
    if (cx + w > x + wmax) break;
    if (tl && LOGO[tl]) {
      o += `<g class="fc tech tlg"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${logoTile(tl, cx + 14, y - 7, 11, true)}<text x="${cx + 28}" y="${y - 1}">${esc(t)}</text></g>`;
      cx += w + 8;
      continue;
    }
    if (hh) {
      o += `<g class="fc ${cl} hrc"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${hring(cx + 13, y - 7, 7, hh)}<text x="${cx + w / 2 + 8}" y="${y - 1}" text-anchor="middle">${esc(t.trim())}</text></g>`;
      cx += w + 8;
      continue;
    }
    o += `<g class="fc${cl ? ' ' + cl : ''}"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${sev ? sevShape(cl, cx + 14, y - 7, 8) : ''}<text x="${sev ? cx + 26 : cx + w / 2}" y="${y - 1}"${sev ? '' : ' text-anchor="middle"'}>${esc(t)}</text></g>`;
    cx += w + 8;
  }
  return `<g class="fstrip">${o}</g>`;
}
/* a loop outline swallows any comment group made only of its own boxes, or one it shares boxes with and would otherwise cut through, so the two dashed edges never cross */
export function loopHull(gr, ids) {
  const r = hullRect(gr, ids);
  if (!r) return r;
  const hit = f => f.l < r.x + r.w && f.r > r.x && f.t < r.y + r.h && f.b > r.y;
  for (const f of (gr._lay && gr._lay.frames) || [])
    if (
      (f.ids.every(i => ids.has(i)) || (hit(f) && f.ids.some(i => ids.has(i)))) &&
      !(f.l <= r.x && f.r >= r.x + r.w && f.t <= r.y && f.b >= r.y + r.h)
    ) {
      const l = Math.min(r.x, f.l - 10),
        t = Math.min(r.y, f.t - 10),
        rr = Math.max(r.x + r.w, f.r + 10),
        b = Math.max(r.y + r.h, f.b + 10);
      r.x = l;
      r.y = t;
      r.w = rr - l;
      r.h = b - t;
    }
  return r;
}
export function hullRect(gr, ids, pad = 16) {
  const ns = gr.nodes.filter(n => ids.has(n.id));
  if (!ns.length) return null;
  const xs = ns.map(n => P(n).x - NW / 2),
    ys = ns.map(n => P(n).y - NH / 2 - ((n._res && n._res.t) || 0)),
    ye = ns.map(n => P(n).y + NH / 2 + ((n._res && n._res.b) || 0));
  return {
    x: Math.min(...xs) - pad,
    y: Math.min(...ys) - pad,
    w: Math.max(...xs) - Math.min(...xs) + NW + pad * 2,
    h: Math.max(...ye) - Math.min(...ys) + pad * 2,
  };
}
export function render() {
  /* v4.25: when only the look changes (detail level, view, lens, wires, compare), crossfade from the old drawing instead of swapping it */
  {
    const sig = [
      S.cur,
      S.mode,
      !!S.heat,
      !!S.mod,
      S.modF || '',
      !!S.only,
      S.wHide ? [...S.wHide].join(',') : '',
      !!S.diff,
      !!S.far,
      !!S.vfar,
    ].join('|');
    const can =
      render._sig &&
      sig !== render._sig &&
      sig.split('|')[0] === render._sig.split('|')[0] &&
      !busy &&
      !reduce &&
      lvLock == null &&
      world.firstChild;
    /* v4.26 lens entrances / v4.28 lens exits: what was switched on plays an entrance; what was switched off plays the reverse */
    const was = render._lz || {},
      now = { heat: !!S.heat, mod: !!S.mod, only: !!S.only, wh: new Set(S.wHide || []) };
    const off = [],
      wout = render._lz ? [...now.wh].filter(x => !was.wh.has(x)) : [];
    if (render._lz) {
      if (was.heat && !now.heat) off.push('heat');
      if (was.mod && !now.mod) off.push('mod');
      if (was.only && !now.only) off.push('only');
      if (wout.length) off.push('wire');
    }
    /* only the lens fields changed? then the exit animations carry it; anything else (level, view, compare) gets the plain crossfade */
    const rest = x => {
      const q = x.split('|');
      return [q[0], q[1], q[7], q[8], q[9]].join('|');
    };
    if (can) {
      if (off.length && rest(sig) === rest(render._sig)) lensExit(off, wout);
      else xfadeOld();
    }
    render._sig = sig;
    if (render._lz && !reduce) {
      const on = [];
      if (now.heat && !was.heat) on.push('heat');
      if (now.mod && !was.mod) on.push('mod');
      if (now.only && !was.only) on.push('only');
      render._win = new Set([...was.wh].filter(x => !now.wh.has(x)));
      if (render._win.size) on.push('wire');
      if (on.length) {
        ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.toggle('lin-' + k, on.includes(k)));
        clearTimeout(render._lt);
        render._lt = setTimeout(() => {
          ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.remove('lin-' + k));
          render._win = null;
        }, 1100);
      }
    }
    render._lz = now;
    if (S.selNode !== render._seln) {
      render._seln = S.selNode;
      if (S.selNode && !reduce) {
        svg.classList.remove('selx');
        void svg.getBoundingClientRect;
        svg.classList.add('selx');
        clearTimeout(render._st);
        render._st = setTimeout(() => svg.classList.remove('selx'), 400);
      }
    }
  }
  /* keep looping animations in phase with one clock, so a re-render (hover, select) never restarts them mid-cycle */ {
    const t = performance.now();
    svg.style.setProperty('--fd16', (-(t % 1600)).toFixed(0) + 'ms');
    svg.style.setProperty('--fd1', (-(t % 1000)).toFixed(0) + 'ms');
    svg.style.setProperty('--fd24', (-(t % 2400)).toFixed(0) + 'ms');
    svg.style.setProperty('--fd11', (-(t % 1100)).toFixed(0) + 'ms');
    svg.style.setProperty('--fd08', (-(t % 800)).toFixed(0) + 'ms');
  }
  const gr = g(S.cur),
    f = F.find(x => x.id === S.sel),
    fw = f && visible(f) ? witness(f, S.cur) : null;
  /* connection animation: a graph that just opened draws itself in rank order; a selected box lights everything upstream and downstream */
  {
    const lv = $('lvTxt');
    if (lv) {
      const L = gr.layer != null ? gr.layer + 1 : S.trail.length;
      lv.textContent = L + '/4';
      $('bLUp').disabled = S.trail.length < 2;
      $('bLDn').disabled = !gr.nodes.some(m => kids(m).length);
    }
  }
  if (render._g !== S.cur) {
    render._g = S.cur;
    render._i0 = performance.now();
    svg.classList.add('intro');
    clearTimeout(render._t);
    render._t = setTimeout(() => svg.classList.remove('intro'), 1500);
  }
  /* v4.26: a re-render during the intro (zooming on, selecting) continues every entry animation where it was, instead of restarting it from invisible */
  svg.style.setProperty('--introD', (-(performance.now() - (render._i0 || 0))).toFixed(0) + 'ms');
  let pe = null,
    pn = null;
  if (S.selNode && !fw && gr.nodes.some(n => n.id === S.selNode)) {
    pe = new Set();
    pn = new Set([S.selNode]);
    for (const dir of ['f', 't']) {
      const o = dir === 'f' ? 't' : 'f',
        q = [S.selNode],
        seen = new Set(q);
      while (q.length) {
        const c = q.shift();
        for (const e of gr.edges)
          if (e[dir] === c) {
            pe.add(e);
            pn.add(e[o]);
            if (!seen.has(e[o])) {
              seen.add(e[o]);
              q.push(e[o]);
            }
          }
      }
    }
  }
  const rk = n => (gr._dir === 'TB' ? n.x : n.x);
  const stepN = S.step != null && f ? f.path[S.step] : null,
    kf = stepN && stepN[0] === S.cur ? stepN[1] : null;
  const nodeSev = new Map(),
    edgeSev = new Map();
  for (const x of F) {
    if (!isOpen(x)) continue;
    const w = witness(x, S.cur);
    if (!w) continue;
    const s = sevOf(x).s;
    w.forEach(n => {
      const o = nodeSev.get(n);
      if (!o || SEVS.indexOf(s) > SEVS.indexOf(o)) nodeSev.set(n, s);
    });
    gr.edges.forEach(e => {
      if (w.has(e.f) && w.has(e.t)) {
        const o = edgeSev.get(e);
        if (!o || SEVS.indexOf(s) > SEVS.indexOf(o)) edgeSev.set(e, s);
      }
    });
  }
  const back = backSet(gr);
  let out = '';
  /* ghost parent frame */
  const FR = (gr._lay && gr._lay.frames) || [];
  if (gr.layer > 0) {
    const all = hullRect(gr, new Set(gr.nodes.map(n => n.id)), 44);
    FR.forEach(f => {
      const x1 = Math.max(all.x + all.w, f.r + 30),
        y1 = Math.max(all.y + all.h, f.b + 30);
      all.x = Math.min(all.x, f.l - 30);
      all.y = Math.min(all.y, f.t - 30);
      all.w = x1 - all.x;
      all.h = y1 - all.y;
    });
    const via = S.trail.length > 1 ? S.from : null;
    const pl = via && G[via.g] ? G[via.g].nodes.find(n => n.id === via.n)?.label : null;
    out += `<rect class="ghost" x="${all.x}" y="${all.y}" width="${all.w}" height="${all.h}" rx="18"/>`;
    if (pl && !gr.lens) out += `<text class="ftxt" x="${all.x + 14}" y="${all.y + 18}">inside ${esc(pl)}</text>`;
  }
  /* comment boxes (open ones under everything; collapsed ones are drawn on top, after the boxes) */
  const cKey = c => S.cur + '#' + c.id,
    isCol = c => (S.cmt && S.cmt[cKey(c)] != null ? S.cmt[cKey(c)] : !!S.vfar);
  const hide = new Set();
  FR.forEach(c => {
    if (isCol(c)) c.ids.forEach(i => hide.add(i));
  });
  S._hide = hide;
  const cTitle = (c, w, fs) => {
    const m = Math.max(4, Math.floor(w / (fs * 0.6)));
    return c.title.length > m ? c.title.slice(0, m - 1) + '…' : c.title;
  };
  for (const c of FR) {
    if (isCol(c)) continue;
    const w = c.r - c.l,
      h = c.b - c.t,
      R = 8,
      meta = S.far ? '' : `${c.n} boxes ▾`,
      mw = meta.length * 6.6 + 14;
    out += `<g class="cmt cc-${c.c}" data-cmt="${esc(c.id)}"><rect class="cmf" x="${c.l}" y="${c.t}" width="${w}" height="${h}" rx="${R}"/><path class="cmh" d="M${c.l} ${c.t + SPACE.ch}V${c.t + R}a${R} ${R} 0 0 1 ${R} ${-R}H${c.r - R}a${R} ${R} 0 0 1 ${R} ${R}V${c.t + SPACE.ch}z"/><text class="cmt-t" x="${c.l + 10}" y="${c.t + (S.far ? 19 : 18)}">${esc(cTitle(c, w - 20 - (meta ? mw : 0), S.far ? 17 : 13.5))}</text>${meta ? `<text class="cmt-m" x="${c.r - 10}" y="${c.t + 17}" text-anchor="end">${meta}</text>` : ''}<title>${esc(c.title + ' · ' + c.src)}</title></g>`;
  }
  /* module lens (v4.16 redesign): each module is a soft tinted region drawn as one shape (padded boxes joined along their own wires,
    like Bubble Sets), a solid name tab, and a matching chip on every box. Comment boxes, loop outlines and other wires step back while it is on. */
  if (S.mod) {
    const M = modsOf(S.cur, gr);
    S._mods = M;
    for (const m of M.list) {
      const ids = new Set(m.ids),
        pd = 16,
        cls = S.modF && S.modF !== m.name ? ' mfade' : '';
      let shp = '';
      for (const id of m.ids) {
        const nd = gr.nodes.find(q => q.id === id);
        if (!nd || (S._hide && S._hide.has(id))) continue;
        const p = P(nd),
          rs = nd._res || { t: 0, b: 0 };
        shp += `<rect x="${(p.x - NW / 2 - pd).toFixed(1)}" y="${(p.y - NH / 2 - pd).toFixed(1)}" width="${NW + 2 * pd}" height="${NH + 2 * pd}" rx="22"/>`;
      }
      for (const e of gr.edges)
        if (ids.has(e.f) && ids.has(e.t) && e.f !== e.t && e._pts)
          shp += `<polyline points="${e._pts.map(q => q.x.toFixed(1) + ',' + q.y.toFixed(1)).join(' ')}"/>`;
      const top = m.ids
        .map(id => gr.nodes.find(q => q.id === id))
        .filter(Boolean)
        .sort((a, b) => P(a).y - P(b).y || P(a).x - P(b).x)[0];
      if (!top) continue;
      const tp = P(top),
        lx = tp.x - NW / 2 - pd,
        ly = tp.y - NH / 2 - pd + 2,
        lw = Math.round(m.name.length * 7.6 + 40);
      out += `<g class="mreg${cls}" style="--mc:var(--m${m.c})" data-mod="${esc(m.name)}"><g class="mfill">${shp}</g><g class="mtab" transform="translate(${lx.toFixed(1)} ${ly.toFixed(1)}) scale(${S.far ? Math.min(3, Math.max(1.3, 0.7 / view.k)).toFixed(2) : 1}) translate(${(-lx).toFixed(1)} ${(-ly).toFixed(1)})"><rect x="${lx.toFixed(1)}" y="${(ly - 26).toFixed(1)}" width="${lw}" height="26" rx="8"/><circle cx="${(lx + 14).toFixed(1)}" cy="${(ly - 13).toFixed(1)}" r="4.5"/><text x="${(lx + 25).toFixed(1)}" y="${(ly - 8.5).toFixed(1)}">${esc(m.name)}</text></g></g>`;
    }
  }
  /* loop hulls */
  const covered = new Set();
  const cyc = cycles(gr);
  for (const x of F) {
    if (!visible(x)) continue;
    const w0 = witness(x, S.cur);
    if (!w0 || w0.size < 2) continue;
    const cy = cyc.find(c => c.every(n => w0.has(n)));
    if (!cy) continue;
    const w = new Set(cy);
    const r = loopHull(gr, w);
    if (!r) continue;
    const st = status(x);
    const c = st === 'open' ? CL[sevOf(x).s] : 'info';
    covered.add([...w].sort().join());
    const dim = f && x.id !== f.id && fw ? ' dim' : '';
    out += `<rect class="hull ${c}${dim}" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="16"/>`;
  }
  for (const c of cyc) {
    const key = [...c].sort().join();
    if ([...covered].some(k => c.every(n => k.split(',').includes(n)))) continue;
    const ids = new Set(c),
      r = loopHull(gr, ids),
      cap = gr.edges.find(e => ids.has(e.f) && ids.has(e.t) && e.max);
    r.h += 16;
    out += `<rect class="hull info${f && fw ? ' dim' : ''}" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="16"/><text class="ftxt hcap" x="${r.x + 10}" y="${r.y + r.h - 7}">loop checked · ${cap ? 'exits after ' + cap.max : 'has an exit'} · OK</text>`;
  }
  /* diff halos */
  const bl = S.diff ? new Set(BLAST[S.cur] || []) : new Set();
  S._bl = bl;
  const newW = new Set();
  if (S.diff) F.filter(x => x.isNew && isOpen(x)).forEach(x => witness(x, S.cur)?.forEach(n => newW.add(n)));
  /* health heat: soft glows under the wires, worst parts glow hottest */
  if (S.heat) out += heatLayer(gr, hide, FR.filter(isCol));
  /* edges */
  const LBS = [];
  svg.classList.toggle('pathon', !!(pe || fw));
  out += gr.edges
    .map(e => {
      if (hide.has(e.f) && hide.has(e.t)) return '';
      const isB = back.has(e),
        { m, pts } = edgeGeom(gr, e, isB),
        sv = edgeSev.get(e),
        k = e.k || 'call';
      /* pins + wire: exec pins are triangles, data pins are dots; long patched runs get square corners and reroute knots */
      const exec = !['http', 'async', 'emits', 'subscribes', 'reads', 'writes', 'effect'].includes(k),
        nb = pts.length - 2,
        knots = nb >= 3;
      const L = pts.length,
        a = pts[L - 2] || pts[0],
        z = pts[L - 1],
        ul = Math.hypot(z.x - a.x, z.y - a.y) || 1,
        ux = (z.x - a.x) / ul,
        uy = (z.y - a.y) / ul;
      const dp = pts.map((q, i) =>
          i === L - 1 ? { x: +(q.x - ux * 6).toFixed(1), y: +(q.y - uy * 6).toFixed(1) } : q,
        ),
        d = pathD(dp, knots ? 0 : SPACE.r);
      const s0 = pts[0],
        s1 = pts[1] || s0,
        sl = Math.hypot(s1.x - s0.x, s1.y - s0.y) || 1,
        vx = (s1.x - s0.x) / sl,
        vy = (s1.y - s0.y) / sl;
      const tri = (c, dx, dy) =>
        `<path class="pin ex" d="M${(c.x + dx * 5).toFixed(1)} ${(c.y + dy * 5).toFixed(1)}L${(c.x - dx * 4 - dy * 5).toFixed(1)} ${(c.y - dy * 4 + dx * 5).toFixed(1)}L${(c.x - dx * 4 + dy * 5).toFixed(1)} ${(c.y - dy * 4 - dx * 5).toFixed(1)}z"/>`;
      const pin = (c, dx, dy) => (exec ? tri(c, dx, dy) : `<circle class="pin da" cx="${c.x}" cy="${c.y}" r="4.5"/>`);
      const pins =
        L > 1
          ? (hide.has(e.f) ? '' : pin(s0, vx, vy)) +
            (hide.has(e.t)
              ? ''
              : pin(exec ? { x: +(z.x - ux * 8).toFixed(1), y: +(z.y - uy * 8).toFixed(1) } : z, ux, uy))
          : '';
      const kn = knots
        ? pts
            .slice(1, -1)
            .map(q => `<circle class="knot" cx="${q.x}" cy="${q.y}" r="3.6"/>`)
            .join('')
        : '';
      const cls = [
        'e',
        'wg-' + wireGroup(e),
        S.wHide && S.wHide.has(wireGroup(e)) ? 'ehide' : '',
        render._win && render._win.has(wireGroup(e)) ? 'win' : '',
        k,
        isB ? 'back' : '',
        sv ? (CL[sv] === 'info' ? 'okl' : CL[sv]) : e.max ? 'okl' : '',
        fw && !(fw.has(e.f) && fw.has(e.t)) ? 'dim' : '',
        fw && fw.has(e.f) && fw.has(e.t) ? 'lit' : '',
        pe ? (pe.has(e) ? 'path' : 'dim') : '',
        kf && e.t === kf && fw && fw.has(e.f) ? 'step' : '',
        e.trace ? 'trace' : '',
        S.heat ? 'hx' + heatEdge(e) : '',
        typeof edgeX === 'function' ? edgeX(e) : '',
      ].join(' ');
      const mk = ['emits', 'subscribes', 'async'].includes(k) ? 'ao' : 'ar';
      const lb = e._lab,
        rps = S.mode === 'runtime' && RTE[S.cur + '#' + e.f + '>' + e.t],
        base = (e.l || '') + (e.max ? ' (max ' + e.max + ')' : ''),
        txt = (isB ? '↺ ' : '') + base + (rps ? (base ? ' · ' : '') + frps(rps) : ''),
        show = e.l || isB || rps,
        lw = LW(e.l || rps ? txt : '↺');
      const lbl =
        lb && show
          ? `<g class="lab${rps ? ' rt' : ''}"><rect x="${(lb.x - lw / 2).toFixed(1)}" y="${(lb.y - lb.h / 2).toFixed(1)}" width="${lw}" height="${lb.h}" rx="${lb.h / 2}"/><text x="${lb.x.toFixed(1)}" y="${(lb.y + 4.2).toFixed(1)}" text-anchor="middle">${esc(e.l || rps ? txt : '↺')}</text></g>`
          : '';
      const glyph = '';
      const me = exec ? '' : ` marker-end="url(#${mk})"`;
      const body =
        k === 'http' ? `<path class="outer" d="${d}"${me}/><path class="inner" d="${d}"/>` : `<path d="${d}"${me}/>`;
      const A0 = gr.nodes.find(n => n.id === e.f),
        dl = Math.round((A0 ? rk(A0) : 0) * 90 + 120),
        fx = `<path class="fl" d="${d}"/><path class="dr" d="${d}" pathLength="1" style="--rd:${dl}ms"/>`;
      if (lbl) LBS.push(`<g class="${cls} elab">${lbl}</g>`);
      return `<g class="${cls}" data-tip="${esc(wireTip(gr, e, k))}">${body}${fx}${kn}${pins}${glyph}</g>`;
    })
    .join('');
  /* wire labels go above every wire, so no line ever crosses a label */
  out += LBS.join('');
  /* nodes */
  out += gr.nodes
    .map(n => {
      if (hide.has(n.id)) return '';
      const p = P(n),
        sv = nodeSev.get(n.id),
        ch = kids(n).length > 0;
      const fade = (fw && !fw.has(n.id)) || (S.only && !sv && !(ch && Object.values(nodeRoll(n)).some(v => v)));
      const cls = [
        'n',
        S.mod && S.modF && modOf(S.cur, n) !== S.modF ? 'mout' : '',
        ch ? 'open' : '',
        n.kind === 'ext' ? 'ext' : '',
        sv ? (CL[sv] === 'info' ? '' : CL[sv]) : '',
        S.selNode === n.id ? 'sel' : '',
        kf === n.id || S.hover === n.id ? 'kf' : '',
        fade ? 'dim' : '',
        n.traceOnly ? 'tonly' : '',
        n.kind === 'db' || n.kind === 'table' ? 'dbn' : '',
        typeof nodeX === 'function' ? nodeX(n) : '',
        pn && !pn.has(n.id) ? 'dimp' : '',
        pn && pn.has(n.id) && n.id !== S.selNode ? 'onp' : '',
      ].join(' ');
      let b = '';
      /* touched by this branch: a ⑂ chip in the strip instead of a ring that collided with the outline */
      /* new on this branch: a green NEW chip in the strip, not another ring around the box */
      /* finding badges sit inside the title bar (right end), like icons on a Blueprint title; the drill corner sits bottom-right */
      let badge = '',
        nb = 0,
        lab2 = [];
      if (ch && !S.far) {
        const r = nodeRoll(n);
        let bx = p.x + NW / 2 - (S.far ? 4 : 15);
        const by = S.far ? p.y - NH / 2 : p.y - NH / 2 + HB / 2 + 1;
        for (const s of ['high', 'med'])
          if (r[s]) {
            badge += `<g class="badge" data-tip="${r[s]} ${s === 'high' ? 'high' : 'medium'}-severity finding${r[s] > 1 ? 's' : ''} inside this box|Rolled up from the layers beneath. Open the box to see where.">${sevShape(s, bx, by, 9.5)}<text x="${bx}" y="${by + 4.2}" text-anchor="middle">${r[s]}</text></g>`;
            bx -= 23;
            nb++;
          }
        if (!S.far) {
          const dx = p.x + NW / 2 - 21,
            dy = p.y - NH / 2 + HB + 52,
            kn = kids(n)
              .map(c => G[c])
              .filter(Boolean),
            cnt = kn.reduce((a, gq) => a + gq.nodes.length, 0);
          badge += `<g class="drill" data-enter="${esc(n.id)}" role="button" aria-label="Open ${esc(n.label)}" data-tip="Open this box|Go one layer down to the ${cnt} boxes inside${kn.length > 1 ? ' (' + kn.length + ' views)' : ''}. Or double-click the box, or keep zooming in."><circle cx="${dx}" cy="${dy}" r="12"/><path d="M${dx - 4.5} ${dy - 1.5}a4.2 4.2 0 1 0 8.4 0a4.2 4.2 0 1 0-8.4 0M${dx + 2.6} ${dy + 1.4}l3.6 3.6M${dx - 2.4} ${dy - 1.5}h4.2M${dx - 0.3} ${dy - 3.6}v4.2"/></g>`;
        }
      }
      const gl = GLY[n.kind] || (n.io ? '⇅' : n.kind === 'db' ? '⛁' : gr.layer === 0 ? '▣' : 'ƒ'),
        x0 = p.x - NW / 2,
        y0 = p.y - NH / 2,
        tx = x0 + (S.far ? 40 : 31);
      /* title: near zoom shrinks the font to fit the bar (13.5 down to 11 px) before it shortens; far zoom wraps onto two lines at the far size */
      const avail = NW - 34 - nb * 23 - 4;
      let tfs = 13.5,
        lab = n.label;
      let lines = [];
      if (S.far) {
        const rb = 0;
        for (const [f, nl] of [
          [26, 1],
          [23, 2],
          [18, 3],
        ]) {
          tfs = f;
          const up = (n.label.match(/[A-Z_]/g) || []).length / n.label.length,
            cwf = f * (0.6 + 0.14 * up),
            c1 = Math.floor((NW - 60 - rb) / cwf),
            c2 = Math.floor((NW - 34) / cwf);
          lines = wrapN(n.label, nl === 1 ? [c1] : nl === 2 ? [c1, c2] : [c1, c2, c2]);
          if (!/…$/.test(lines[lines.length - 1] || '') && !lines.some(l => /-$/.test(l))) break;
        }
        lab = lines[0] || '';
        lab2 = lines.slice(1);
      } else {
        tfs = Math.max(11, Math.min(13.5, avail / (n.label.length * 0.6)));
        const mc = Math.floor(avail / (tfs * 0.6));
        if (n.label.length > mc) {
          tfs = 12;
          [lab, lab2] = wrap2(n.label, Math.floor(avail / 7.2), Math.floor((NW - 24) / 7.6));
          lab2 = lab2 ? [lab2] : [];
        }
      }
      if (!S.far && !Array.isArray(lab2)) lab2 = [];
      const smax = Math.floor((NW - 24) / 7.3),
        tch = techOf(S.cur, n),
        tl = tch ? tch.s.slice(0, 3).join(' · ') : '',
        sub0 = tl || n.sub,
        sub = sub0 && !(lab2.length && !S.far) ? (sub0.length > smax - 2 ? sub0.slice(0, smax - 3) + '…' : sub0) : '';
      const ty = S.far
          ? y0 + (gr._dir === 'TB' ? 37 : 34) + tfs * 0.35 - (lab2.length * tfs * 1.1) / 2
          : y0 + HB / 2 + 5,
        dbY = n.kind === 'db' || n.kind === 'table' ? (S.far ? 7 : 19) : 0;
      const isNew = newW.has(n.id),
        strip = S.far
          ? farStrip(n, gr, x0 + 10 + (dbY ? 6 : 0), y0 + NH - 14 - (dbY ? 8 : 0), NW - 20 - (dbY ? 12 : 0), isNew)
          : detailStrip(n, gr, x0 + 12, y0 + HB + 56 + (dbY ? 6 : 0), NW - 24 - (ch ? 30 : 0), isNew);
      const aria = `${n.label}${n.sub ? ', ' + n.sub : ''}${sv ? ', in a loop with a ' + SN[sv] + ' finding' : ''}${ch ? ', opens ' + kids(n).length + ' layer view' + (kids(n).length > 1 ? 's' : '') : ''}`;
      return `<g class="${cls} k-${KC(n)}" style="--rd:${Math.round(rk(n) * 90)}ms" data-id="${esc(n.id)}" tabindex="${S.focus === n.id ? 0 : -1}" role="button" aria-label="${esc(aria)}">${b}${nodeShape(n, p)}${(() => {
        const ic = icoOf(S.cur, n),
          bl = boxLogo(S.cur, n);
        if (bl && LOGO[bl])
          return S.far ? logoTile(bl, x0 + 21, ty + dbY - 7.5, 17, true) : logoTile(bl, x0 + 18, ty + dbY - 4.5, 12);
        if (S.far)
          return (
            `<circle class="glw" cx="${x0 + 21}" cy="${(ty + dbY - 7.5).toFixed(1)}" r="14"/>` +
            (ic
              ? icon(ic, x0 + 21, ty + dbY - 7.5, 17)
              : `<text class="gl" x="${x0 + 21}" y="${ty + dbY}" text-anchor="middle">${gl}</text>`)
          );
        return ic
          ? icon(ic, x0 + 18, ty + dbY - 4.5, 14)
          : `<text class="gl" x="${x0 + 12}" y="${ty + dbY}">${gl}</text>`;
      })()}<text class="t" x="${tx}" y="${ty + dbY}" style="font-size:${S.far ? `min(var(--fz),${tfs}px)` : tfs.toFixed(1) + 'px'}">${esc(lab)}</text>${lab2.map((l, i) => (S.far ? `<text class="t" x="${x0 + 12}" y="${(ty + tfs * 1.1 * (i + 1)).toFixed(1)}" style="font-size:min(var(--fz),${tfs}px)">${esc(l)}</text>` : `<text class="t t2" x="${x0 + 12}" y="${y0 + HB + 25}" style="font-size:13px">${esc(l)}</text>`)).join('')}${sub ? (tl && !boxLogo(S.cur, n) ? `${LANGLOGO[tch.l] && LOGO[LANGLOGO[tch.l]] ? logo(LANGLOGO[tch.l], x0 + 18, y0 + HB + 20.5 + dbY * 0.55, 12) : `<circle class="ldot" cx="${x0 + 17}" cy="${y0 + HB + 21 + dbY * 0.55}" r="4" style="fill:${LANG[tch.l][1]}"/>`}<text class="s tech" x="${x0 + 26}" y="${y0 + HB + 25 + dbY * 0.55}">${esc(sub)}</text>` : `<text class="s" x="${x0 + 14}" y="${y0 + HB + 25 + dbY * 0.55}">${esc(sub)}</text>`) : ''}${strip}<title>${esc(n.label + (n.sub ? ' · ' + n.sub : '') + (tch ? ' · ' + tch.s.join(', ') : '') + (S.heat ? (h => ` · health ${h.score}/100, ${HM_T[h.b]}${h.why.length ? ': ' + h.why.join(', ') : ''}`)(healthOf(S.cur, n)) : ''))}</title>${badge}</g>`;
    })
    .join('');
  for (const c of FR) {
    if (!isCol(c)) continue;
    const w = c.r - c.l,
      h = c.b - c.t,
      capT = Math.min(h * 0.4, (w - 24) / (c.title.length * 0.6));
    let hi = 0,
      md = 0;
    F.filter(isOpen).forEach(f => {
      const wi = witness(f, S.cur);
      if (wi && c.ids.some(i => wi.has(i))) {
        sevOf(f).s === 'high' ? hi++ : md++;
      }
    });
    const mt = `${c.n} boxes${hi ? ' · ' + hi + ' high' : ''}${md ? ' · ' + md + ' medium' : ''}`;
    let T = capT,
      M = Math.min(T * 0.55, (w - 24) / (mt.length * 0.6));
    const gp = 4,
      need = 1.5 * T + gp + Math.max(1.5 * M, M + 8),
      f = Math.min(1, (h - 16) / need);
    T *= f;
    M *= f;
    const top = c.t + (h - (1.5 * T + gp * f + Math.max(1.5 * M, M + 8 * f))) / 2,
      cyT = top + 0.75 * T,
      cyM = top + 1.5 * T + gp * f + Math.max(0.75 * M, M / 2 + 4 * f);
    out += `<g class="cmt col cc-${c.c}" data-cmt="${esc(c.id)}" role="button" tabindex="-1" aria-label="${esc(c.title)}, ${c.n} boxes collapsed. Open."><rect class="cmc" x="${c.l}" y="${c.t}" width="${w}" height="${h}" rx="10"/><text class="cmt-t big" x="${c.l + w / 2}" y="${cyT.toFixed(1)}" dominant-baseline="central" text-anchor="middle" style="font-size:min(var(--fzc),${T.toFixed(1)}px)">${esc(c.title)}</text><text class="cmt-m big" x="${c.l + w / 2}" y="${cyM.toFixed(1)}" dominant-baseline="central" text-anchor="middle" style="font-size:min(var(--fzm),${M.toFixed(1)}px)">${esc(mt)}</text><title>${esc(c.title + ' · ' + c.src)}</title></g>`;
  }
  if (typeof overlay === 'function') out += overlay(gr);
  world.innerHTML = out;
  if (!gr.nodes.some(n => n.id === S.focus)) S.focus = gr.nodes[0].id;
  const fe = world.querySelector(`.n[data-id="${CSS.escape(S.focus)}"]`);
  if (fe) fe.setAttribute('tabindex', '0');
  apply();
  drawFx();
}
/* v4.25: the detail level (far at 72%, very far at 25%) only changes with hysteresis, and is frozen at the target level while a camera tween runs,
   so a zoom or layer change re-renders at most once instead of popping in, out and in again */
let lvLock = null;
export function apply() {
  const kk = lvLock != null ? lvLock : view.k,
    far = S.far ? kk < 0.75 : kk < 0.7;
  {
    const bd = $('board');
    if (bd) {
      let st = 24 * view.k;
      while (st < 14) st *= 2;
      while (st > 56) st /= 2;
      const M = st * 4,
        md = (v, m) => ((v % m) + m) % m;
      bd.style.setProperty('--gs', st.toFixed(2) + 'px');
      bd.style.setProperty('--gm', M.toFixed(2) + 'px');
      bd.style.setProperty('--gx', md(view.x, M).toFixed(1) + 'px');
      bd.style.setProperty('--gy', md(view.y, M).toFixed(1) + 'px');
    }
  }
  svg.classList.toggle('vvfar', view.k < 0.16);
  svg.style.setProperty('--fz', Math.min(26, 13 / view.k).toFixed(1) + 'px');
  svg.style.setProperty('--fzc', (15 / view.k).toFixed(1) + 'px');
  svg.style.setProperty('--fzm', (12 / view.k).toFixed(1) + 'px');
  const vfar = S.vfar ? kk < 0.27 : kk < 0.23;
  if (far !== !!S.far || vfar !== !!S.vfar) {
    S.far = far;
    S.vfar = vfar;
    svg.classList.toggle('far', far);
    if (world.innerHTML) render();
  }
  const T = `translate(${view.x} ${view.y}) scale(${view.k})`;
  world.setAttribute('transform', T);
  fx.setAttribute('transform', T);
  {
    const xo = svg.querySelector('g.xold');
    if (xo) xo.setAttribute('transform', T);
  }
  if (typeof navUpdate === 'function') navUpdate();
  if (typeof miniVP === 'function') miniVP();
}
/* crossfade for a detail-level switch while the person zooms: a copy of the old drawing sits on top and fades out over the new one */
function xfadeOld() {
  svg.querySelectorAll('g.xold').forEach(o => o.remove());
  const o = world.cloneNode(true);
  o.removeAttribute('id');
  o.setAttribute('class', 'xold');
  o.setAttribute('aria-hidden', 'true');
  o.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  world.after(o);
  const a = o.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: 220,
    easing: 'cubic-bezier(.2,0,0,1)',
    fill: 'forwards',
  });
  a.onfinish = () => o.remove();
}
/* v4.28: a lens switched off leaves the way it came. A copy of the old drawing shows only the lens parts and plays the entrance backwards over the new drawing;
   boxes and wires that were dimmed or stepped back by the lens ease back to full strength */
function lensExit(off, wout) {
  svg.querySelectorAll('g.xold').forEach(o => o.remove());
  const o = world.cloneNode(true);
  o.removeAttribute('id');
  o.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  o.setAttribute('aria-hidden', 'true');
  o.setAttribute('class', 'xold lx ' + off.map(k => 'lx-' + k).join(' '));
  if (wout.length) o.querySelectorAll(wout.map(gq => '.e.wg-' + gq).join(',')).forEach(e => e.classList.add('wout'));
  if (off.includes('only')) {
    render._undim = new Set([...world.querySelectorAll('.n.dim,.n.dimp')].map(n => n.dataset.id));
  }
  world.after(o);
  setTimeout(() => o.remove(), 620);
  off.forEach(k => svg.classList.add('lout-' + k));
  clearTimeout(lensExit._t);
  lensExit._t = setTimeout(() => {
    ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.remove('lout-' + k));
  }, 700);
  if (render._undim)
    queueMicrotask(() => {
      (render._undim || []).forEach(id =>
        world.querySelector(`.n[data-id="${CSS.escape(id)}"]`)?.classList.add('undim'),
      );
      render._undim = null;
    });
}
export function drawFx() {
  const extra =
    (typeof fxX === 'function' ? fxX() : '') +
    (S.upc > 0
      ? `<g class="uphint"><text x="${((svg.clientWidth / 2 - view.x) / view.k).toFixed(0)}" y="${((90 - view.y) / view.k).toFixed(0)}" text-anchor="middle" style="font-size:${(15 / view.k).toFixed(1)}px">${S.upc >= 1 ? 'Release to go up a layer' : 'Keep pinching out to go up a layer'}</text></g>`
      : '');
  if (!S.charge) {
    fx.innerHTML = extra;
    return;
  }
  const n = g(S.cur).nodes.find(m => m.id === S.charge.id);
  if (!n) {
    fx.innerHTML = extra;
    return;
  }
  /* the charge ring sits 6 px outside the card, so its radius is the card's + 6 (cylinders keep 14, like their selection ring) */
  const p = P(n),
    per = 2 * (NW + NH + 24),
    crx = n.kind === 'db' || n.kind === 'table' ? 14 : nodeRx(n) + 6;
  fx.innerHTML = `<rect class="charge" x="${p.x - NW / 2 - 6}" y="${p.y - NH / 2 - 6}" width="${NW + 12}" height="${NH + 12}" rx="${crx}" stroke-dasharray="${(S.charge.p * per).toFixed(0)} ${per}"/><text x="${p.x}" y="${p.y + NH / 2 + 24}" text-anchor="middle" font-size="12.5" fill="var(--ok)">keep zooming to enter</text>`;
}
export function fit() {
  const gr = g(S.cur),
    ins = typeof insets === 'function' ? insets() : { l: 10, r: 10, t: 10, b: 10 },
    W = Math.max(120, (svg.clientWidth || 600) - ins.l - ins.r),
    H = Math.max(120, (svg.clientHeight || 400) - ins.t - ins.b),
    xs = gr.nodes.map(n => P(n).x - NW / 2),
    ys = gr.nodes.map(n => P(n).y - NH / 2);
  const FRs = (gr._lay && gr._lay.frames) || [];
  const E = gr._lay && gr._lay.ext;
  const x0 = Math.min(...xs, ...FRs.map(f => f.l), E ? E.l : Infinity) - 30,
    x1 = Math.max(...xs.map(x => x + NW), ...FRs.map(f => f.r), E ? E.r : -Infinity) + 30,
    y0 = Math.min(...ys, ...FRs.map(f => f.t), E ? E.t : Infinity) - 50,
    y1 = Math.max(...ys.map(y => y + NH), ...FRs.map(f => f.b), E ? E.b : -Infinity) + 30;
  let k = Math.min(W / (x1 - x0), H / (y1 - y0), 1.25),
    cx = (x0 + x1) / 2,
    cy = (y0 + y1) / 2;
  /* phone: never fit below a readable size; centre on what matters instead (selection, then the worst finding here) */
  /* desktop never fits below .33, where far-zoom titles (26 px) would drop under 8.5 px on screen */
  if (S.mobile) {
    k = Math.max(0.28, Math.min(1, W / (x1 - x0)));
  } else k = Math.max(0.33, k);
  if ((x1 - x0) * k > W + 1 || (y1 - y0) * k > H + 1) {
    const sel = gr.nodes.find(n => n.id === S.selNode);
    let ns = sel ? [sel] : [];
    if (!ns.length && S.sel) {
      const w = witness(
        F.find(f => f.id === S.sel),
        S.cur,
      );
      if (w) ns = gr.nodes.filter(n => w.has(n.id));
    }
    if (!ns.length) {
      const hot = gr.nodes.filter(
        n => direct(S.cur, n.id).some(isOpen) || (kids(n).length && (nodeRoll(n).high || nodeRoll(n).med)),
      );
      ns = hot.length ? hot : gr.nodes;
    }
    const nx = ns.map(n => P(n).x),
      ny = ns.map(n => P(n).y);
    cx = Math.max(x0 + W / k / 2, Math.min(x1 - W / k / 2, (Math.min(...nx) + Math.max(...nx)) / 2));
    cy = Math.max(y0 + H / k / 2, Math.min(y1 - H / k / 2, (Math.min(...ny) + Math.max(...ny)) / 2));
    if ((y1 - y0) * k < H) cy = (y0 + y1) / 2;
    if ((x1 - x0) * k < W) cx = (x0 + x1) / 2;
  }
  return { k, x: ins.l + W / 2 - cx * k, y: ins.t + H / 2 - cy * k };
}
export const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
export function tween(to, ms, done, lock, hold) {
  if (reduce) {
    view = { ...to };
    apply();
    done && done();
    return;
  }
  const from = { ...view },
    t0 = performance.now();
  busy = true;
  if (lock != null) lvLock = lock;
  const step = t => {
    const u = Math.min(1, (t - t0) / ms),
      e = u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2;
    view = { k: from.k + (to.k - from.k) * e, x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e };
    apply();
    if (u < 1) requestAnimationFrame(step);
    else {
      busy = false;
      if (lock != null && !hold) {
        lvLock = null;
        apply();
      }
      done && done();
    }
  };
  requestAnimationFrame(step);
}
export function focusOn(n, k) {
  const ins = typeof insets === 'function' ? insets() : { l: 0, r: 0, t: 0, b: 0 },
    W = svg.clientWidth - ins.l - ins.r,
    H = svg.clientHeight - ins.t - ins.b,
    p = P(n);
  return { k, x: ins.l + W / 2 - p.x * k, y: ins.t + H / 2 - p.y * k };
}
export function announce(t) {
  $('live').textContent = t;
}
export function setGraph(id, o = {}) {
  if (!G[id]) return;
  S.cur = id;
  if (typeof syncMode === 'function') syncMode();
  S.trail = o.trail || defaultTrail(id);
  if (o.from) S.from = o.from;
  else if (!o.keepFrom || !S.from || !kids(G[S.from.g]?.nodes.find(n => n.id === S.from.n) || {}).includes(id))
    S.from = fromFor(S.trail);
  S.selNode = o.node || null;
  S.charge = null;
  S.focus = o.node || null;
  if (location.hash.slice(1) !== id)
    try {
      history[o.how === 'in' ? 'pushState' : 'replaceState'](null, '', '#' + id);
    } catch (e) {}
  render();
  ui();
  fitV = fit();
  calm = performance.now() + 600;
  if (o.how === 'in' && !reduce) {
    lvLock = fitV.k;
    view = {
      k: fitV.k * 0.35,
      x: (svg.clientWidth / 2) * (1 - 0.35) + fitV.x * 0.35,
      y: (svg.clientHeight / 2) * (1 - 0.35) + fitV.y * 0.35,
    };
    apply();
    tween(fitV, 420, null, fitV.k);
  } else if (o.how === 'out' && o.via && !reduce) {
    const n = g(id).nodes.find(m => m.id === o.via);
    if (n) {
      lvLock = fitV.k;
      view = focusOn(n, fitV.k * 3.4);
      apply();
      tween(fitV, 480, null, fitV.k);
    } else {
      view = { ...fitV };
      apply();
    }
  } else {
    view = { ...fitV };
    apply();
  }
  if (o.node) {
    const el = world.querySelector(`.n[data-id="${CSS.escape(o.node)}"]`);
    if (el) {
      el.classList.add('pulse');
      setTimeout(() => el.classList.remove('pulse'), 3200);
    }
  }
  const gr = g(id),
    cnt = F.filter(f => isOpen(f) && witness(f, id)).length;
  announce(
    `${LAYERS[gr.layer]} layer: ${gr.title}. ${gr.nodes.length} boxes, ${cnt} finding${cnt === 1 ? '' : 's'} here.`,
  );
}
export function enter(nid) {
  const n = g(S.cur).nodes.find(m => m.id === nid);
  if (!n || !kids(n).length || busy) return;
  const target = kids(n)[0];
  const go = () => setGraph(target, { how: 'in', trail: [...S.trail, target], from: { g: S.cur, n: nid } });
  if (reduce) {
    go();
    return;
  }
  /* going down: everything but the box fades, the camera dives into it, and a veil in the box's colour covers the swap */
  const el = world.querySelector(`.n[data-id="${CSS.escape(nid)}"]`);
  if (el) el.classList.add('portal');
  svg.classList.add('leaving');
  const p = P(n),
    col = el ? getComputedStyle(el.querySelector('.hd') || el).fill : 'var(--node)';
  fx.insertAdjacentHTML(
    'beforeend',
    `<rect class="veil" x="${p.x - NW / 2}" y="${p.y - NH / 2}" width="${NW}" height="${NH}" rx="${nodeRx(n)}" fill="${col}" opacity="0"><animate attributeName="opacity" from="0" to=".55" dur=".3s" fill="freeze"/></rect>`,
  );
  tween(
    focusOn(n, view.k * 3.4),
    320,
    () => {
      lvLock = null;
      svg.classList.remove('leaving');
      go();
      drawFx();
      svg.classList.add('arriving');
      setTimeout(() => svg.classList.remove('arriving'), 600);
    },
    view.k,
    true,
  );
}
export function up() {
  if (S.trail.length < 2 || busy) return;
  const t = S.trail.slice(0, -1),
    p = t[t.length - 1],
    cur = S.cur;
  const via = g(p).nodes.find(n => kids(n).includes(cur))?.id;
  const prevFrom =
    t.length > 1 ? { g: t[t.length - 2], n: g(t[t.length - 2]).nodes.find(n => kids(n).includes(p))?.id } : null;
  const go = () => setGraph(p, { how: 'out', via, trail: t, from: prevFrom || undefined, keepFrom: !prevFrom });
  if (reduce) {
    go();
    return;
  }
  /* going up: this layer shrinks and fades into its parent box, then the parent layer pulls back out around it */
  svg.classList.add('leaving');
  tween(
    {
      k: view.k * 0.4,
      x: (svg.clientWidth / 2) * (1 - 0.4) + view.x * 0.4,
      y: (svg.clientHeight / 2) * (1 - 0.4) + view.y * 0.4,
    },
    260,
    () => {
      lvLock = null;
      svg.classList.remove('leaving');
      go();
      const el = via && world.querySelector(`.n[data-id="${CSS.escape(via)}"]`);
      if (el) el.classList.add('via');
      svg.classList.add('rising');
      setTimeout(() => {
        svg.classList.remove('rising');
        el && el.classList.remove('via');
      }, 1100);
    },
    view.k,
    true,
  );
}
let chargeT = null;
export function zoomAt(px, py, f, src) {
  if (busy || performance.now() < calm) return;
  const touch = src === 'touch',
    f0 = f;
  f = Math.min(S.mobile ? 2.5 : 4, Math.max(0.12, view.k * f)) / view.k;
  if (Math.abs(f - 1) < 1e-4) return;
  const k = view.k * f;
  view = { k, x: px - (px - view.x) * f, y: py - (py - view.y) * f };
  const lim = fitV.k * 2.3;
  if (k > lim) {
    const w = (px - view.x) / k,
      h = (py - view.y) / k;
    const n = g(S.cur)
      .nodes.filter(n => kids(n).length)
      .map(n => ({ n, d: Math.hypot(P(n).x - w, P(n).y - h) }))
      .sort((a, b) => a.d - b.d)[0];
    const c = lim / k;
    view = { k: lim, x: px - (px - view.x) * c, y: py - (py - view.y) * c };
    /* touch: the ring fills with the extra pinch (about 1.8× past the limit) and the layer opens only when the fingers lift */
    if (touch && n && n.d < NW * 0.9) {
      if (!S.charge || S.charge.id !== n.n.id) S.charge = { id: n.n.id, p: 0 };
      S.charge.p = Math.min(1, S.charge.p + Math.max(0, Math.log(f0)) / Math.log(1.8));
      clearTimeout(chargeT);
      apply();
      drawFx();
      return;
    }
    if (n && n.d < NW * 0.9) {
      if (!S.charge || S.charge.id !== n.n.id) S.charge = { id: n.n.id, p: 0 };
      S.charge.p = Math.min(1, S.charge.p + 0.2);
      clearTimeout(chargeT);
      chargeT = setTimeout(() => {
        S.charge = null;
        drawFx();
      }, 650);
      apply();
      drawFx();
      if (S.charge.p >= 1) {
        S.charge = null;
        drawFx();
        enter(n.n.id);
      }
      return;
    }
  }
  if (k < fitV.k * 0.65) {
    if (touch && S.trail.length > 1) {
      S.upc = Math.min(1, (S.upc || 0) + Math.max(0, -Math.log(f0)) / Math.log(1.6));
      const c = (fitV.k * 0.65) / k;
      view = { k: fitV.k * 0.65, x: px - (px - view.x) * c, y: py - (py - view.y) * c };
      apply();
      drawFx();
      return;
    }
    if (S.trail.length > 1) {
      up();
      return;
    }
    const c = (fitV.k * 0.65) / k;
    view = { k: fitV.k * 0.65, x: px - (px - view.x) * c, y: py - (py - view.y) * c };
  }
  apply();
}
/** An imported name can't be assigned to, so other files set it here. */
export function putView(v) {
  return (view = v);
}
/** An imported name can't be assigned to, so other files set it here. */
export function putFitV(v) {
  return (fitV = v);
}
