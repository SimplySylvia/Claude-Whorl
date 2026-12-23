import { $, esc } from './env.js';
import { G, LAYERS, SAMPLE } from './data/index.js';
import { S, SEVS, SN, direct, kids, nodeRoll, sevOf } from './state.js';
import { setGraph, sevIcon } from './map.js';
import { layout, showTab } from './shell.js';

/* ================= OUTLINE (ARIA tree) ================= */
export const EXP = new Set(SAMPLE ? ['n:system:pay', 'n:system:ow', 'g:f-checkout'] : []);
function treeKids(item) {
  const out = [];
  if (item.type === 'g') {
    for (const n of G[item.gid].nodes)
      out.push({ type: 'n', gid: item.gid, nid: n.id, key: 'n:' + item.gid + ':' + n.id });
  } else {
    const n = G[item.gid].nodes.find(m => m.id === item.nid);
    for (const c of kids(n)) out.push({ type: 'g', gid: c, key: 'g:' + c + ':' + item.key });
  }
  return out;
}
function itemLabel(it) {
  if (it.type === 'g') {
    const gr = G[it.gid];
    return { t: `${LAYERS[gr.layer]}: ${gr.title}`, s: gr.seed || gr.file || '' };
  }
  const n = G[it.gid].nodes.find(m => m.id === it.nid),
    d = direct(it.gid, it.nid),
    r = kids(n).length ? nodeRoll(n) : null;
  const worst = d
    .map(f => sevOf(f).s)
    .concat(r ? (r.high ? ['high'] : r.med ? ['med'] : []) : [])
    .sort((a, b) => SEVS.indexOf(b) - SEVS.indexOf(a))[0];
  return {
    t: n.label,
    s: [
      n.sub,
      d.length ? `${d.length} finding${d.length > 1 ? 's' : ''} here` : '',
      r && r.high + r.med ? `${r.high} high, ${r.med} medium beneath` : '',
    ]
      .filter(Boolean)
      .join(' · '),
    w: worst,
  };
}
let OSEL = 'n:system:' + (SAMPLE ? 'pay' : G.system?.nodes[0]?.id);
export function outline() {
  const rows = [];
  if (S.selNode) {
    const k = 'n:' + S.cur + ':' + S.selNode;
    if (
      k !== OSEL &&
      (S.cur === 'system' || EXP.has('g:' + S.cur) || [...EXP].some(x => x.startsWith('g:' + S.cur + ':')))
    )
      OSEL = k;
  }
  const walk = (it, lvl, seen) => {
    const k = treeKids(it),
      exp = EXP.has(it.key);
    rows.push({ it, lvl, has: k.length > 0, exp });
    if (exp && !seen.has(it.gid + '|' + it.nid)) {
      const s2 = new Set(seen);
      s2.add(it.gid + '|' + it.nid);
      k.forEach(c => walk(c, lvl + 1, s2));
    }
  };
  G.system.nodes.forEach(n => walk({ type: 'n', gid: 'system', nid: n.id, key: 'n:system:' + n.id }, 1, new Set()));
  if (!rows.some(r => r.it.key === OSEL)) OSEL = rows[0].it.key;
  $('outline').innerHTML =
    `<p class="note">The map as a tree. Arrows move, Right opens, Enter shows it on the map.</p><ul role="tree" aria-label="Logic map outline" id="tree">${rows
      .map(r => {
        const L = itemLabel(r.it);
        return `<li role="treeitem" aria-level="${r.lvl}" ${r.has ? `aria-expanded="${r.exp}"` : ''} aria-selected="${r.it.key === OSEL}" tabindex="${r.it.key === OSEL ? 0 : -1}" data-key="${esc(r.it.key)}" style="padding-left:${(r.lvl - 1) * 18}px"><span class="ol"><span class="tw" aria-hidden="true">${r.has ? (r.exp ? '▾' : '▸') : ''}</span><span>${L.w ? sevIcon(L.w) + `<span class="sr">${SN[L.w]} severity. </span>` : ''}</span><span class="lb">${esc(L.t)}${L.s ? `<small>${esc(L.s)}</small>` : ''}</span></span></li>`;
      })
      .join('')}</ul>`;
  OROWS = rows;
}
export let OROWS = [];
export function treeKey(e) {
  const li = e.target.closest('[role=treeitem]');
  if (!li) return;
  const i = OROWS.findIndex(r => r.it.key === li.dataset.key),
    r = OROWS[i];
  let mv = null;
  if (e.key === 'ArrowDown') mv = OROWS[i + 1];
  else if (e.key === 'ArrowUp') mv = OROWS[i - 1];
  else if (e.key === 'ArrowRight') {
    if (r.has && !r.exp) {
      EXP.add(r.it.key);
      outline();
    } else mv = OROWS[i + 1];
  } else if (e.key === 'ArrowLeft') {
    if (r.exp) {
      EXP.delete(r.it.key);
      outline();
    } else {
      for (let j = i - 1; j >= 0; j--)
        if (OROWS[j].lvl < r.lvl) {
          mv = OROWS[j];
          break;
        }
    }
  } else if (e.key === 'Enter' || e.key === ' ') {
    showItem(r.it);
  } else return;
  e.preventDefault();
  if (mv) {
    OSEL = mv.it.key;
    outline();
  }
  const el = $('outline').querySelector(`[data-key="${CSS.escape(OSEL)}"]`);
  el && el.focus();
}
export function showItem(it) {
  setView('map');
  if (it.type === 'g') setGraph(it.gid);
  else setGraph(it.gid, { node: it.nid });
}
export function setView(v) {
  S.view = 'map';
  if (v === 'out') {
    if (S.mobile) showTab('layers', { snap: 'half' });
    else {
      S.lp = true;
      layout(true);
    }
  }
}
/** An imported name can't be assigned to, so other files set it here. */
export function putOSEL(v) {
  return (OSEL = v);
}
