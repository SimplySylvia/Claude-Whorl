import { formatRate, runtimeText } from '../core/format.js';
import { G, QCHIP, RT, RTE, SMFNS, SMLOOP, SMSYS, SMW } from '../data/index.js';
import { MACHINE_SHORT } from '../model/machines.js';
import { BOX_W, chipWidth } from './sizes.js';

export function reserveOf(gid, n, gr) {
  const k = gid + '#' + n.id;
  let b = 0,
    t = 0,
    w = BOX_W;
  const W = x => {
    w = Math.max(w, x);
  };
  if (SMFNS[gid] && gr.nodes[0] === n) {
    b += 22;
    W(chipWidth(SMFNS[gid]));
  }
  if (SMW[k]) {
    b += 22;
    const v = SMW[k];
    W(chipWidth(`◆ ${MACHINE_SHORT[v[0]] || G[v[0]].title}: ${v[3] || ''} → ${v[1]}`));
  }
  if (gid === 'system' && SMSYS[n.id]) {
    b += 22;
    W(chipWidth(`◆ ${G[SMSYS[n.id][0]].title} · 2 issues`));
  }
  if (gr.lens === 'index' && n.child) b += 22;
  if (QCHIP[k]) {
    b += 22;
    W(chipWidth('⛁ ' + QCHIP[k][0]));
  }
  if (SMLOOP[k]) {
    b += 26;
    W(214);
  }
  let wt = BOX_W;
  if (RT[k]) {
    t = 40;
    wt = Math.max(BOX_W, chipWidth(runtimeText(RT[k])));
  }
  return { t, b: b ? b + 6 : 0, w, wt };
}

export function wireText(e, gid) {
  const base = (e.l || '') + (e.max ? ' (max ' + e.max + ')' : '');
  const r = gid && RTE[gid + '#' + e.f + '>' + e.t];
  return r ? base + (base ? ' · ' : '') + formatRate(r) : base;
}
