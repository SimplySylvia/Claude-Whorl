import { $, esc, reducedMotion } from '../core/dom.js';
import { formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { BLAST, F, G, RTE } from '../data/index.js';
import { centre, pathD } from '../layout/geometry.js';
import { hullRect, loopHull } from '../layout/hulls.js';
import { BOX_H, BOX_W, SPACE, TITLE_H, labelWidth } from '../layout/sizes.js';
import {
  SEVERITIES,
  SEVERITY_CLASSES,
  SEVERITY_NAMES,
  boxesIn,
  findingsBeneath,
  isOpen,
  severityOf,
  status,
  visible,
} from '../model/findings.js';
import { backWires, cycles, graphOf, kids } from '../model/graph.js';
import { HEAT_WORDS, healthOf } from '../model/health.js';
import { moduleOf, modulesOf } from '../model/modules.js';
import { LANGUAGES, LANGUAGE_LOGOS, techOf } from '../model/tech.js';
import { KIND_GLYPHS, boxClasses, boxShape, kindClass } from './boxes.js';
import { applyView, busy, detailLock, view } from './camera.js';
import { drawEffects } from './effects.js';
import { heatLayer } from './heat.js';
import { boxLogo, icon, logo, logoTile, pictogramFor } from './icons.js';
import { LOGO } from './logos.js';
import { overlay } from './overlay.js';
import { severityShape } from './severity.js';
import { detailStrip, farStrip } from './strips.js';
import { svg, world } from './surface.js';
import { textWidth, wrapLines, wrapTwo } from './text.js';
import { crossfade, playLensExit } from './transitions.js';
import { wireClasses, wireGroup, wireHeat, wirePath, wireTip } from './wires.js';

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
      !reducedMotion &&
      detailLock == null &&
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
      if (off.length && rest(sig) === rest(render._sig)) playLensExit(off, wout);
      else crossfade();
    }
    render._sig = sig;
    if (render._lz && !reducedMotion) {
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
      if (S.selNode && !reducedMotion) {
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
  const gr = graphOf(S.cur),
    f = F.find(x => x.id === S.sel),
    fw = f && visible(f) ? boxesIn(f, S.cur) : null;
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
    const w = boxesIn(x, S.cur);
    if (!w) continue;
    const s = severityOf(x).s;
    w.forEach(n => {
      const o = nodeSev.get(n);
      if (!o || SEVERITIES.indexOf(s) > SEVERITIES.indexOf(o)) nodeSev.set(n, s);
    });
    gr.edges.forEach(e => {
      if (w.has(e.f) && w.has(e.t)) {
        const o = edgeSev.get(e);
        if (!o || SEVERITIES.indexOf(s) > SEVERITIES.indexOf(o)) edgeSev.set(e, s);
      }
    });
  }
  // Boxes in a finding are outlined. A wire is coloured only where it closes a suspect loop, or belongs to the chosen finding.
  const loops = cycles(gr).map(c => new Set(c));
  for (const e of edgeSev.keys())
    if (!(fw && fw.has(e.f) && fw.has(e.t)) && !loops.some(c => c.has(e.f) && c.has(e.t))) edgeSev.delete(e);
  // What is beneath a box shows on its edge too, so that a red one can be followed down.
  for (const n of gr.nodes) {
    const r = kids(n).length ? findingsBeneath(n) : {},
      s = r.high ? 'high' : r.med ? 'med' : null,
      o = nodeSev.get(n.id);
    if (s && (!o || SEVERITIES.indexOf(s) > SEVERITIES.indexOf(o))) nodeSev.set(n.id, s);
  }
  const back = backWires(gr);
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
      size = S.far ? 17 : 13,
      tall = S.far ? 28 : 24,
      meta = S.far ? '' : `${c.n} boxes ▾`,
      mw = meta ? meta.length * 7.3 + 10 : 0,
      title = cTitle(c, w - 52 - mw, size),
      tw = textWidth(title, `600 ${size}px Urbanist`),
      x = c.l + 14,
      y = c.t - tall / 2;
    out += `<g class="cmt cc-${c.c}" data-cmt="${esc(c.id)}"><rect class="cmf" x="${c.l}" y="${c.t}" width="${w}" height="${h}" rx="18"/><rect class="cmh" x="${x}" y="${y}" width="${(tw + mw + 24).toFixed(1)}" height="${tall}" rx="${tall / 2}"/><text class="cmt-t" x="${x + 12}" y="${y + tall / 2 + size * 0.35}">${esc(title)}</text>${meta ? `<text class="cmt-m" x="${(x + 22 + tw).toFixed(1)}" y="${y + 16}">${meta}</text>` : ''}<title>${esc(c.title + ' · ' + c.src)}</title></g>`;
  }
  /* module lens (v4.16 redesign): each module is a soft tinted region drawn as one shape (padded boxes joined along their own wires,
    like Bubble Sets), a solid name tab, and a matching chip on every box. Comment boxes, loop outlines and other wires step back while it is on. */
  if (S.mod) {
    const M = modulesOf(S.cur, gr);
    S._mods = M;
    for (const m of M.list) {
      const ids = new Set(m.ids),
        pd = 16,
        cls = S.modF && S.modF !== m.name ? ' mfade' : '';
      let shp = '';
      for (const id of m.ids) {
        const nd = gr.nodes.find(q => q.id === id);
        if (!nd || (S._hide && S._hide.has(id))) continue;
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
        lw = Math.round(m.name.length * 7.6 + 40);
      out += `<g class="mreg${cls}" style="--mc:var(--m${m.c})" data-mod="${esc(m.name)}"><g class="mfill">${shp}</g><g class="mtab" transform="translate(${lx.toFixed(1)} ${ly.toFixed(1)}) scale(${S.far ? Math.min(3, Math.max(1.3, 0.7 / view.k)).toFixed(2) : 1}) translate(${(-lx).toFixed(1)} ${(-ly).toFixed(1)})"><rect x="${lx.toFixed(1)}" y="${(ly - 26).toFixed(1)}" width="${lw}" height="26" rx="8"/><circle cx="${(lx + 14).toFixed(1)}" cy="${(ly - 13).toFixed(1)}" r="4.5"/><text x="${(lx + 25).toFixed(1)}" y="${(ly - 8.5).toFixed(1)}">${esc(m.name)}</text></g></g>`;
    }
  }
  /* loop hulls */
  const covered = new Set();
  const cyc = cycles(gr);
  for (const x of F) {
    if (!visible(x)) continue;
    const w0 = boxesIn(x, S.cur);
    if (!w0 || w0.size < 2) continue;
    const cy = cyc.find(c => c.every(n => w0.has(n)));
    if (!cy) continue;
    const w = new Set(cy);
    const r = loopHull(gr, w);
    if (!r) continue;
    const st = status(x);
    const c = st === 'open' ? SEVERITY_CLASSES[severityOf(x).s] : 'info';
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
  if (S.diff) F.filter(x => x.isNew && isOpen(x)).forEach(x => boxesIn(x, S.cur)?.forEach(n => newW.add(n)));
  /* health heat: soft glows under the wires, worst parts glow hottest */
  if (S.heat) out += heatLayer(gr, hide, FR.filter(isCol));
  /* edges */
  const LBS = [];
  svg.classList.toggle('pathon', !!(pe || fw));
  out += gr.edges
    .map(e => {
      if (hide.has(e.f) && hide.has(e.t)) return '';
      const isB = back.has(e),
        { m, pts } = wirePath(gr, e, isB),
        sv = edgeSev.get(e),
        k = e.k || 'call';
      const L = pts.length,
        a = pts[L - 2] || pts[0],
        z = pts[L - 1],
        ul = Math.hypot(z.x - a.x, z.y - a.y) || 1,
        ux = (z.x - a.x) / ul,
        uy = (z.y - a.y) / ul;
      const dp = pts.map((q, i) =>
          i === L - 1 ? { x: +(q.x - ux * 3).toFixed(1), y: +(q.y - uy * 3).toFixed(1) } : q,
        ),
        d = pathD(dp, SPACE.r);
      /* a ring where the wire starts, an open arrowhead where it ends */
      const s0 = pts[0],
        ex = z.x - ux * 3,
        ey = z.y - uy * 3,
        wing = side => `${(ex - ux * 7 + side * uy * 5).toFixed(1)} ${(ey - uy * 7 - side * ux * 5).toFixed(1)}`;
      const pins =
        L > 1
          ? (hide.has(e.f) ? '' : `<circle class="pin" cx="${s0.x}" cy="${s0.y}" r="4"/>`) +
            (hide.has(e.t) ? '' : `<path class="pin" d="M${wing(1)}L${ex.toFixed(1)} ${ey.toFixed(1)}L${wing(-1)}"/>`)
          : '';
      const cls = [
        'e',
        'wg-' + wireGroup(e),
        S.wHide && S.wHide.has(wireGroup(e)) ? 'ehide' : '',
        render._win && render._win.has(wireGroup(e)) ? 'win' : '',
        k,
        isB ? 'back' : '',
        sv ? (SEVERITY_CLASSES[sv] === 'info' ? 'okl' : SEVERITY_CLASSES[sv]) : e.max ? 'okl' : '',
        fw && !(fw.has(e.f) && fw.has(e.t)) ? 'dim' : '',
        fw && fw.has(e.f) && fw.has(e.t) ? 'lit' : '',
        pe ? (pe.has(e) ? 'path' : 'dim') : '',
        kf && e.t === kf && fw && fw.has(e.f) ? 'step' : '',
        e.trace ? 'trace' : '',
        S.heat ? 'hx' + wireHeat(e) : '',
        wireClasses(e),
      ].join(' ');
      const lb = e._lab,
        rps = S.mode === 'runtime' && RTE[S.cur + '#' + e.f + '>' + e.t],
        base = (e.l || '') + (e.max ? ' (max ' + e.max + ')' : ''),
        txt = (isB ? '↺ ' : '') + base + (rps ? (base ? ' · ' : '') + formatRate(rps) : ''),
        show = e.l || isB || rps,
        lw = labelWidth(e.l || rps ? txt : '↺');
      const lbl =
        lb && show
          ? `<g class="lab${rps ? ' rt' : ''}"><rect x="${(lb.x - lw / 2).toFixed(1)}" y="${(lb.y - lb.h / 2).toFixed(1)}" width="${lw}" height="${lb.h}" rx="${lb.h / 2}"/><text x="${lb.x.toFixed(1)}" y="${(lb.y + 4.2).toFixed(1)}" text-anchor="middle">${esc(e.l || rps ? txt : '↺')}</text></g>`
          : '';
      const body = `<path class="glow" d="${d}"/><path class="wire" d="${d}"/>`;
      const A0 = gr.nodes.find(n => n.id === e.f),
        dl = Math.round((A0 ? rk(A0) : 0) * 90 + 120),
        fx = `<path class="fl" d="${d}"/><path class="dr" d="${d}" pathLength="1" style="--rd:${dl}ms"/>`;
      if (lbl) LBS.push(`<g class="${cls} elab">${lbl}</g>`);
      return `<g class="${cls}" data-tip="${esc(wireTip(gr, e, k))}">${body}${fx}${pins}</g>`;
    })
    .join('');
  /* wire labels go above every wire, so no line ever crosses a label */
  out += LBS.join('');
  /* nodes */
  out += gr.nodes
    .map(n => {
      if (hide.has(n.id)) return '';
      const p = centre(n),
        sv = nodeSev.get(n.id),
        ch = kids(n).length > 0;
      const fade = (fw && !fw.has(n.id)) || (S.only && !sv && !(ch && Object.values(findingsBeneath(n)).some(v => v)));
      const cls = [
        'n',
        S.mod && S.modF && moduleOf(S.cur, n) !== S.modF ? 'mout' : '',
        ch ? 'open' : '',
        n.kind === 'ext' ? 'ext' : '',
        sv ? (SEVERITY_CLASSES[sv] === 'info' ? '' : SEVERITY_CLASSES[sv]) : '',
        S.selNode === n.id ? 'sel' : '',
        kf === n.id || S.hover === n.id ? 'kf' : '',
        fade ? 'dim' : '',
        n.traceOnly ? 'tonly' : '',
        n.kind === 'db' || n.kind === 'table' ? 'dbn' : '',
        boxClasses(n),
        pn && !pn.has(n.id) ? 'dimp' : '',
        pn && pn.has(n.id) && n.id !== S.selNode ? 'onp' : '',
      ].join(' ');
      let b = '';
      /* touched by this branch: a ⑂ chip in the strip instead of a ring that collided with the outline */
      /* new on this branch: a green "new" chip in the strip, not another ring around the box */
      /* finding badges sit inside the title bar (right end), like icons on a Blueprint title; the way in sits bottom-right */
      let badge = '',
        nb = 0,
        lab2 = [];
      if (ch && !S.far) {
        const r = findingsBeneath(n);
        let bx = p.x + BOX_W / 2 - (S.far ? 4 : 15);
        const by = S.far ? p.y - BOX_H / 2 : p.y - BOX_H / 2 + TITLE_H / 2 + 1;
        for (const s of ['high', 'med'])
          if (r[s]) {
            badge += `<g class="badge" data-tip="${r[s]} ${s === 'high' ? 'high' : 'medium'}-severity finding${r[s] > 1 ? 's' : ''} inside this box|Rolled up from the layers beneath. Open the box to see where."><rect x="${bx - 20}" y="${by - 10}" width="31" height="20" rx="10"/>${severityShape(s, bx - 11, by, 5)}<text x="${bx + 2}" y="${by + 4.2}" text-anchor="middle">${r[s]}</text></g>`;
            bx -= 34;
            nb++;
          }
        if (!S.far) {
          const dx = p.x + BOX_W / 2 - 21,
            dy = p.y - BOX_H / 2 + TITLE_H + 52,
            kn = kids(n)
              .map(c => G[c])
              .filter(Boolean),
            cnt = kn.reduce((a, gq) => a + gq.nodes.length, 0);
          badge += `<g class="drill" data-enter="${esc(n.id)}" role="button" aria-label="Open ${esc(n.label)}" data-tip="Open this box|Go one layer down to the ${cnt} boxes inside${kn.length > 1 ? ' (' + kn.length + ' views)' : ''}. Or double-click the box, or keep zooming in."><circle cx="${dx}" cy="${dy}" r="12"/><path d="M${dx - 4.5} ${dy - 1.5}a4.2 4.2 0 1 0 8.4 0a4.2 4.2 0 1 0-8.4 0M${dx + 2.6} ${dy + 1.4}l3.6 3.6M${dx - 2.4} ${dy - 1.5}h4.2M${dx - 0.3} ${dy - 3.6}v4.2"/></g>`;
        }
      }
      const gl = KIND_GLYPHS[n.kind] || (n.io ? '⇅' : n.kind === 'db' ? '⛁' : gr.layer === 0 ? '▣' : 'ƒ'),
        x0 = p.x - BOX_W / 2,
        y0 = p.y - BOX_H / 2,
        tx = x0 + (S.far ? 40 : 31);
      /* title: near zoom shrinks the font to fit the bar (13.5 down to 11 px) before it shortens; far zoom wraps onto two lines at the far size */
      const avail = BOX_W - 34 - nb * 34 - 4;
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
            c1 = Math.floor((BOX_W - 60 - rb) / cwf),
            c2 = Math.floor((BOX_W - 34) / cwf);
          lines = wrapLines(n.label, nl === 1 ? [c1] : nl === 2 ? [c1, c2] : [c1, c2, c2]);
          if (!/…$/.test(lines[lines.length - 1] || '') && !lines.some(l => /-$/.test(l))) break;
        }
        lab = lines[0] || '';
        lab2 = lines.slice(1);
      } else {
        tfs = Math.max(11, Math.min(13.5, avail / (n.label.length * 0.6)));
        const mc = Math.floor(avail / (tfs * 0.6));
        if (n.label.length > mc) {
          tfs = 12;
          [lab, lab2] = wrapTwo(n.label, Math.floor(avail / 7.2), Math.floor((BOX_W - 24) / 7.6));
          lab2 = lab2 ? [lab2] : [];
        }
      }
      if (!S.far && !Array.isArray(lab2)) lab2 = [];
      // 8 px a letter: some systems round each letter of this font up from 7.6.
      const smax = Math.floor((BOX_W - 38) / 8),
        tch = techOf(S.cur, n),
        tl = tch ? tch.s.slice(0, 3).join(' · ') : '',
        sub0 = tl || n.sub,
        sub = sub0 && !(lab2.length && !S.far) ? (sub0.length > smax ? sub0.slice(0, smax - 1) + '…' : sub0) : '';
      const ty = S.far
          ? y0 + (gr._dir === 'TB' ? 37 : 34) + tfs * 0.35 - (lab2.length * tfs * 1.1) / 2
          : y0 + TITLE_H / 2 + 5,
        dbY = n.kind === 'db' || n.kind === 'table' ? (S.far ? 7 : 19) : 0;
      const isNew = newW.has(n.id),
        strip = S.far
          ? farStrip(
              n,
              gr,
              x0 + 10 + (dbY ? 6 : 0),
              y0 + BOX_H - 14 - (dbY ? 8 : 0),
              BOX_W - 20 - (dbY ? 12 : 0),
              isNew,
            )
          : detailStrip(n, gr, x0 + 12, y0 + TITLE_H + 56 + (dbY ? 6 : 0), BOX_W - 24 - (ch ? 30 : 0), isNew);
      const aria = `${n.label}${n.sub ? ', ' + n.sub : ''}${sv ? ', in a loop with a ' + SEVERITY_NAMES[sv] + ' finding' : ''}${ch ? ', opens ' + kids(n).length + ' layer view' + (kids(n).length > 1 ? 's' : '') : ''}`;
      return `<g class="${cls} k-${kindClass(n)}" style="--rd:${Math.round(rk(n) * 90)}ms" data-id="${esc(n.id)}" tabindex="${S.focus === n.id ? 0 : -1}" role="button" aria-label="${esc(aria)}">${b}${boxShape(n, p)}${(() => {
        const ic = pictogramFor(S.cur, n),
          bl = boxLogo(S.cur, n);
        if (bl && LOGO[bl])
          return S.far ? logoTile(bl, x0 + 21, ty + dbY - 7.5, 17, true) : logoTile(bl, x0 + 18, ty + dbY - 4.5, 12);
        if (S.far)
          return ic
            ? icon(ic, x0 + 21, ty + dbY - 7.5, 17)
            : `<text class="gl" x="${x0 + 21}" y="${ty + dbY}" text-anchor="middle">${gl}</text>`;
        return ic
          ? icon(ic, x0 + 18, ty + dbY - 4.5, 14)
          : `<text class="gl" x="${x0 + 12}" y="${ty + dbY}">${gl}</text>`;
      })()}<text class="t" x="${tx}" y="${ty + dbY}" style="font-size:${S.far ? `min(var(--fz),${tfs}px)` : tfs.toFixed(1) + 'px'}">${esc(lab)}</text>${lab2.map((l, i) => (S.far ? `<text class="t" x="${x0 + 12}" y="${(ty + tfs * 1.1 * (i + 1)).toFixed(1)}" style="font-size:min(var(--fz),${tfs}px)">${esc(l)}</text>` : `<text class="t t2" x="${x0 + 12}" y="${y0 + TITLE_H + 25}" style="font-size:13px">${esc(l)}</text>`)).join('')}${sub ? (tl && !boxLogo(S.cur, n) ? `${LANGUAGE_LOGOS[tch.l] && LOGO[LANGUAGE_LOGOS[tch.l]] ? logo(LANGUAGE_LOGOS[tch.l], x0 + 18, y0 + TITLE_H + 20.5 + dbY * 0.55, 12) : `<circle class="ldot" cx="${x0 + 17}" cy="${y0 + TITLE_H + 21 + dbY * 0.55}" r="4" style="fill:${LANGUAGES[tch.l][1]}"/>`}<text class="s tech" x="${x0 + 26}" y="${y0 + TITLE_H + 25 + dbY * 0.55}">${esc(sub)}</text>` : `<text class="s" x="${x0 + 14}" y="${y0 + TITLE_H + 25 + dbY * 0.55}">${esc(sub)}</text>`) : ''}${strip}<title>${esc(n.label + (n.sub ? ' · ' + n.sub : '') + (tch ? ' · ' + tch.s.join(', ') : '') + (S.heat ? (h => ` · health ${h.score}/100, ${HEAT_WORDS[h.b]}${h.why.length ? ': ' + h.why.join(', ') : ''}`)(healthOf(S.cur, n)) : ''))}</title>${badge}</g>`;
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
  out += overlay(gr);
  world.innerHTML = out;
  if (!gr.nodes.some(n => n.id === S.focus)) S.focus = gr.nodes[0].id;
  const fe = world.querySelector(`.n[data-id="${CSS.escape(S.focus)}"]`);
  if (fe) fe.setAttribute('tabindex', '0');
  applyView();
  drawEffects();
}
