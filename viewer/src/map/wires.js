import { S } from '../core/state.js';
import { along, pathD } from '../layout/geometry.js';
import { layoutGraph } from '../layout/index.js';
import { graphOf } from '../model/graph.js';
import { healthOf } from '../model/health.js';
import { playStep } from '../views/play.js';

export function wirePath(gr, e, back) {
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

export function wireTip(gr, e, k) {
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
export function wireHeat(e) {
  const gr = graphOf(S.cur),
    n = gr.nodes.find(m => m.id === e.t);
  return n ? healthOf(S.cur, n).b : 0;
}

export function wireClasses(e) {
  const st = S.play && playStep();
  return (st && st.g === S.cur && st.from === e.f && st.n === e.t ? 'step' : '') + (e.ung ? ' ung' : '');
}
