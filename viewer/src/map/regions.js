/** What lies behind the boxes: the edge of the picture, groups, modules and the outlines of loops. */

import { esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { hullRect, loopHull } from '../layout/hulls.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { SEVERITY_CLASSES, boxesIn, isOpen, severityOf, status, visible } from '../model/findings.js';
import { modulesOf } from '../model/modules.js';
import { view } from './camera.js';
import { textWidth } from './text.js';

/**
 * Draw the faint edge around a picture, with the name of the box it is inside.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing on the System picture and above it, which aren't inside anything.
 */
export function layerFrame({ gr, frames }) {
  if (gr.layer < 1) return '';
  const all = hullRect(gr, new Set(gr.nodes.map(n => n.id)), 44);
  frames.forEach(f => {
    const x1 = Math.max(all.x + all.w, f.r + 30),
      y1 = Math.max(all.y + all.h, f.b + 30);
    all.x = Math.min(all.x, f.l - 30);
    all.y = Math.min(all.y, f.t - 30);
    all.w = x1 - all.x;
    all.h = y1 - all.y;
  });
  const via = S.trail.length > 1 ? S.from : null;
  const pl = via && G[via.g] ? G[via.g].nodes.find(n => n.id === via.n)?.label : null;
  let out = `<rect class="ghost" x="${all.x}" y="${all.y}" width="${all.w}" height="${all.h}" rx="18"/>`;
  if (pl && !gr.lens) out += `<text class="ftxt" x="${all.x + 14}" y="${all.y + 18}">inside ${esc(gr.name ? gr.title : pl)}</text>`; // a list names a flow by the end of its path
  return out;
}

/**
 * Cut a group's title to fit.
 *
 * Parameters
 * ----------
 * c : Object
 *     The group.
 * w : number
 *     The width there is.
 * size : number
 *     The size of the letters.
 *
 * Returns
 * -------
 * string
 *     The title, ending in … when it was cut.
 */
const shorten = (c, w, size) => {
  const max = Math.max(4, Math.floor(w / (size * 0.6)));
  return c.title.length > max ? c.title.slice(0, max - 1) + '…' : c.title;
};

/**
 * Draw each open group as a frame with its title across the top edge.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function openGroups({ frames, isCollapsed }) {
  let out = '';
  for (const c of frames) {
    if (isCollapsed(c)) continue;
    const w = c.r - c.l,
      h = c.b - c.t,
      size = S.far ? 17 : 13,
      tall = S.far ? 28 : 24,
      meta = S.far ? '' : `${c.n} boxes ▾`,
      mw = meta ? meta.length * 7.3 + 10 : 0,
      title = shorten(c, w - 52 - mw, size),
      tw = textWidth(title, `600 ${size}px Urbanist`),
      x = c.l + 14,
      y = c.t - tall / 2;
    out += `<g class="cmt cc-${c.c}" data-cmt="${esc(c.id)}"><rect class="cmf" x="${c.l}" y="${c.t}" width="${w}" height="${h}" rx="18"/><rect class="cmh" x="${x}" y="${y}" width="${(tw + mw + 24).toFixed(1)}" height="${tall}" rx="${tall / 2}"/><text class="cmt-t" x="${x + 12}" y="${y + tall / 2 + size * 0.35}">${esc(title)}</text>${meta ? `<text class="cmt-m" x="${(x + 22 + tw).toFixed(1)}" y="${y + 16}">${meta}</text>` : ''}<title>${esc(c.title + ' · ' + c.src)}</title></g>`;
  }
  return out;
}

/**
 * Draw each closed group as one large card, in place of its boxes.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG. The title is as large as fits, with the number of boxes and open findings below it.
 */
export function collapsedGroups({ frames, isCollapsed }) {
  let out = '';
  for (const c of frames) {
    if (!isCollapsed(c)) continue;
    const w = c.r - c.l,
      h = c.b - c.t,
      capT = Math.min(h * 0.4, (w - 24) / (c.title.length * 0.6));
    let hi = 0,
      md = 0;
    F.filter(isOpen).forEach(f => {
      const wi = boxesIn(f, S.cur);
      if (wi && c.ids.some(i => wi.has(i))) {
        severityOf(f).s === 'high' ? hi++ : md++;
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
  return out;
}

/**
 * Colour the ground under each module's boxes and the wires between them.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing while the module lens is off.
 */
export function moduleRegions({ gr, hidden }) {
  if (!S.mod) return '';
  const M = modulesOf(S.cur, gr);
  S._mods = M;
  let out = '';
  for (const m of M.list) {
    const ids = new Set(m.ids),
      pd = 16,
      cls = S.modF && S.modF !== m.name ? ' mfade' : '';
    let shp = '';
    for (const id of m.ids) {
      const nd = gr.nodes.find(q => q.id === id);
      if (!nd || hidden.has(id)) continue;
      const p = centre(nd),
        rs = nd._res || { t: 0, b: 0 };
      shp += `<rect x="${(p.x - BOX_W / 2 - pd).toFixed(1)}" y="${(p.y - BOX_H / 2 - pd).toFixed(1)}" width="${BOX_W + 2 * pd}" height="${BOX_H + 2 * pd}" rx="22"/>`;
    }
    for (const e of gr.edges)
      if (ids.has(e.f) && ids.has(e.t) && e.f !== e.t && e._pts)
        shp += `<polyline points="${e._pts.map(q => q.x.toFixed(1) + ',' + q.y.toFixed(1)).join(' ')}"/>`;
    const top = m.ids
      .map(id => gr.nodes.find(q => q.id === id))
      .filter(Boolean)
      .sort((a, b) => centre(a).y - centre(b).y || centre(a).x - centre(b).x)[0];
    if (!top) continue;
    const tp = centre(top),
      lx = tp.x - BOX_W / 2 - pd,
      ly = tp.y - BOX_H / 2 - pd + 2,
      lw = Math.round(m.label.length * 7.6 + 40);
    out += `<g class="mreg${cls}" style="--mc:var(--m${m.c})" data-mod="${esc(m.name)}"><g class="mfill">${shp}</g><g class="mtab" transform="translate(${lx.toFixed(1)} ${ly.toFixed(1)}) scale(${S.far ? Math.min(3, Math.max(1.3, 0.7 / view.k)).toFixed(2) : 1}) translate(${(-lx).toFixed(1)} ${(-ly).toFixed(1)})"><rect x="${lx.toFixed(1)}" y="${(ly - 26).toFixed(1)}" width="${lw}" height="26" rx="8"/><circle cx="${(lx + 14).toFixed(1)}" cy="${(ly - 13).toFixed(1)}" r="4.5"/><text x="${(lx + 25).toFixed(1)}" y="${(ly - 8.5).toFixed(1)}">${esc(m.label)}</text></g></g>`;
  }
  return out;
}

/**
 * Draw a dashed outline around each loop.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG. A loop with a finding has the finding's colour. The others are blue, with a caption that says how they end.
 */
export function loopOutlines({ gr, loops, picked, lit }) {
  const covered = new Set();
  let out = '';
  for (const x of F) {
    if (!visible(x)) continue;
    const w0 = boxesIn(x, S.cur);
    if (!w0 || w0.size < 2) continue;
    const cy = loops.find(c => c.every(n => w0.has(n)));
    if (!cy) continue;
    const w = new Set(cy);
    const r = loopHull(gr, w);
    if (!r) continue;
    const st = status(x);
    const c = st === 'open' ? SEVERITY_CLASSES[severityOf(x).s] : 'info';
    covered.add([...w].sort().join());
    const dim = lit && x.id !== picked.id ? ' dim' : '';
    out += `<rect class="hull ${c}${dim}" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="16"/>`;
  }
  for (const c of loops) {
    const key = [...c].sort().join();
    if ([...covered].some(k => c.every(n => k.split(',').includes(n)))) continue;
    const ids = new Set(c),
      r = loopHull(gr, ids),
      cap = gr.edges.find(e => ids.has(e.f) && ids.has(e.t) && e.max);
    r.h += 16;
    out += `<rect class="hull info${lit ? ' dim' : ''}" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="16"/><text class="ftxt hcap" x="${r.x + 10}" y="${r.y + r.h - 7}">loop checked · ${cap ? 'exits after ' + cap.max : 'has an exit'} · OK</text>`;
  }
  return out;
}
