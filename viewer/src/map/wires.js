import { esc } from '../core/dom.js';
import { formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { RTE } from '../data/index.js';
import { along, pathD } from '../layout/geometry.js';
import { layoutGraph } from '../layout/index.js';
import { SPACE, labelWidth } from '../layout/sizes.js';
import { SEVERITY_CLASSES } from '../model/findings.js';
import { graphOf } from '../model/graph.js';
import { healthOf } from '../model/health.js';
import { playStep } from '../views/play.js';
import { svg } from './surface.js';
import { wiresEntering } from './transitions.js';

export function wirePath(gr, e) {
  if (!e._pts) {
    layoutGraph(gr, S.cur);
  }
  const pts = e._pts,
    lab = e._lab;
  if (!pts) return { d: '', m: { x: 0, y: 0 }, pts: [] };
  return { d: pathD(pts), m: lab ? { x: lab.x, y: lab.y } : along(pts, 0.5), pts, lab };
}

/* wire groups the person can show or hide (v4.20) */
export const WIRE_GROUPS = [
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
const WIRE_KINDS = {
  call: ['Call', 'Solid line, open arrow: one box calls the other and waits for the answer.'],
  http: ['HTTP request', 'Solid line, open arrow: a call over the network to another service.'],
  async: ['Async hand-off', 'Dotted line: work is handed off and nobody waits for it.'],
  emits: ['Emits an event', 'Dotted line: an event or queue message is published.'],
  subscribes: ['Subscribes', 'Dotted line: this box listens for those events.'],
  reads: ['Reads data', 'Line into a table or store: a read.'],
  writes: ['Writes data', 'Line into a table or store: a write.'],
  effect: ['Side effect', 'A side effect, such as a React effect running again.'],
  back: ['Loops back', 'Marked ↺: control goes back to an earlier step.'],
  retry: ['Retry', 'Marked ↺: the step runs again after a failure.'],
  continue: ['Continue', 'Marked ↺: the loop goes round again.'],
};

function wireTip(gr, e, k) {
  const nm = id => {
    const n = gr.nodes.find(q => q.id === id);
    return n ? n.label : id;
  };
  const w = e.trace
    ? ['Seen in traces', 'A connection only seen in Datadog traces, not in the code.']
    : WIRE_KINDS[k] || WIRE_KINDS.call;
  return `${w[0]}: ${nm(e.f)} → ${nm(e.t)}${e.l ? ' (' + e.l + ')' : ''}|${w[1]}`;
}

/* a wire carries the heat of the box it calls into (Kiali / service-map style): calls into a failing box glow hot */
function wireHeat(e) {
  const gr = graphOf(S.cur),
    n = gr.nodes.find(m => m.id === e.t);
  return n ? healthOf(S.cur, n).b : 0;
}

function wireClasses(e) {
  const st = S.play && playStep();
  return (st && st.g === S.cur && st.from === e.f && st.n === e.t ? 'step' : '') + (e.ung ? ' ung' : '');
}

export function wires(scene) {
  const { gr, hidden, lit, through } = scene;
  svg.classList.toggle('pathon', !!(through || lit));
  const shown = gr.edges.filter(e => !(hidden.has(e.f) && hidden.has(e.t)));
  return shown.map(e => wireLine(scene, e)).join('') + shown.map(e => wireLabel(scene, e)).join('');
}

function wireState({ back, wireSeverity, lit, through, stepBox }, e) {
  const severity = SEVERITY_CLASSES[wireSeverity.get(e)],
    group = wireGroup(e),
    inFinding = lit?.has(e.f) && lit.has(e.t);
  return [
    'e',
    `wg-${group}`,
    S.wHide?.has(group) ? 'ehide' : '',
    wiresEntering?.has(group) ? 'win' : '',
    e.k || 'call',
    back.has(e) ? 'back' : '',
    severity ? (severity === 'info' ? 'okl' : severity) : e.max ? 'okl' : '',
    lit && !inFinding ? 'dim' : '',
    inFinding ? 'lit' : '',
    through ? (through.wires.has(e) ? 'path' : 'dim') : '',
    stepBox && e.t === stepBox && lit?.has(e.f) ? 'step' : '',
    e.trace ? 'trace' : '',
    S.heat ? `hx${wireHeat(e)}` : '',
    wireClasses(e),
  ].join(' ');
}

function wireLine(scene, e) {
  const { gr } = scene,
    { pts } = wirePath(gr, e),
    { d, pins } = wireEnds(scene, e, pts),
    from = gr.nodes.find(n => n.id === e.f),
    delay = Math.round((from?.x ?? 0) * 90 + 120);
  return (
    `<g class="${wireState(scene, e)}" data-tip="${esc(wireTip(gr, e, e.k || 'call'))}">` +
    `<path class="glow" d="${d}"/><path class="wire" d="${d}"/><path class="fl" d="${d}"/>` +
    `<path class="dr" d="${d}" pathLength="1" style="--rd:${delay}ms"/>${pins}</g>`
  );
}

function wireEnds({ hidden }, e, pts) {
  const start = pts[0],
    end = pts.at(-1),
    before = pts.at(-2) ?? start,
    length = Math.hypot(end.x - before.x, end.y - before.y) || 1,
    ux = (end.x - before.x) / length,
    uy = (end.y - before.y) / length,
    tip = { x: end.x - ux * 3, y: end.y - uy * 3 };
  const d = pathD([...pts.slice(0, -1), { x: +tip.x.toFixed(1), y: +tip.y.toFixed(1) }], SPACE.r);
  if (pts.length < 2) return { d, pins: '' };
  const wing = side => `${(tip.x - ux * 7 + side * uy * 5).toFixed(1)} ${(tip.y - uy * 7 - side * ux * 5).toFixed(1)}`;
  const ring = `<circle class="pin" cx="${start.x}" cy="${start.y}" r="4"/>`,
    arrow = `<path class="pin" d="M${wing(1)}L${tip.x.toFixed(1)} ${tip.y.toFixed(1)}L${wing(-1)}"/>`;
  return { d, pins: (hidden.has(e.f) ? '' : ring) + (hidden.has(e.t) ? '' : arrow) };
}

function wireLabel(scene, e) {
  const at = e._lab,
    back = scene.back.has(e),
    rate = S.mode === 'runtime' && RTE[`${S.cur}#${e.f}>${e.t}`];
  if (!at || !(e.l || back || rate)) return '';
  const words = (e.l || '') + (e.max ? ` (max ${e.max})` : ''),
    full = (back ? '↺ ' : '') + words + (rate ? (words ? ' · ' : '') + formatRate(rate) : ''),
    text = e.l || rate ? full : '↺',
    w = labelWidth(text);
  return (
    `<g class="${wireState(scene, e)} elab"><g class="lab${rate ? ' rt' : ''}">` +
    `<rect x="${(at.x - w / 2).toFixed(1)}" y="${(at.y - at.h / 2).toFixed(1)}" width="${w}" height="${at.h}" rx="${at.h / 2}"/>` +
    `<text x="${at.x.toFixed(1)}" y="${(at.y + 4.2).toFixed(1)}" text-anchor="middle">${esc(text)}</text></g></g>`
  );
}
