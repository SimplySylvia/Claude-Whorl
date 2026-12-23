import { S } from '../core/state.js';
import { RT } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_W } from '../layout/sizes.js';
import { healthOf } from '../model/health.js';

/* v4.14 heat field, built the way map heatmaps are: every box adds a soft kernel whose weight is how badly it is doing and whose radius grows with its traffic; the kernels blend into one field, and a filter maps the blended density onto one colour ramp (dark, magenta, red, orange, pale yellow: lightness rises with heat, so it reads in grey and for red-green colour blindness). Healthy boxes add nothing; they get a calm ring instead. */
function heatWeight(gid, n) {
  const h = healthOf(gid, n);
  if (h.b === 0) return null;
  const r = RT[gid + '#' + n.id],
    t = r && r.rps ? Math.min(1, Math.log10(r.rps + 1) / 3) : 0.35;
  return { w: Math.min(1, Math.pow(h.bad, 1.15)), rad: BOX_W * 0.48 + t * BOX_W * 0.42 + h.bad * 30, h };
}

export function heatLayer(gr, hide, cols) {
  let o = '<g class="hmapf" filter="url(#hmf)" aria-hidden="true">';
  const k = (x, y, v, sx = 1, sy = 1) => {
    o += `<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="${(v.rad * sx).toFixed(1)}" ry="${(v.rad * 0.72 * sy).toFixed(1)}" fill="white" fill-opacity="${v.w.toFixed(3)}"/>`;
  };
  for (const n of gr.nodes) {
    if (hide.has(n.id)) continue;
    const v = heatWeight(S.cur, n);
    if (v) {
      const p = centre(n);
      k(p.x, p.y, v);
    }
  }
  for (const c of cols) {
    let w = null;
    for (const id of c.ids) {
      const n = gr.nodes.find(m => m.id === id);
      if (!n) continue;
      const v = heatWeight(S.cur, n);
      if (v && (!w || v.w > w.w)) w = v;
    }
    if (w)
      k(
        (c.l + c.r) / 2,
        (c.t + c.b) / 2,
        w,
        Math.max(1, (c.r - c.l) / (w.rad * 2)),
        Math.max(1, (c.b - c.t) / (w.rad * 1.44)),
      );
  }
  return o + '</g>';
}

/* score ring: a small gauge, the arc is the score out of 100 (X-Ray / Grafana node-graph style ring) */
export function scoreRing(cx, cy, r, h) {
  const a = Math.max(0.02, h.score / 100),
    C = 2 * Math.PI * r;
  return `<circle class="hrg-t" cx="${cx}" cy="${cy}" r="${r}"/><circle class="hrg hm${h.b}" cx="${cx}" cy="${cy}" r="${r}" stroke-dasharray="${(C * a).toFixed(2)} ${C.toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"/>`;
}
