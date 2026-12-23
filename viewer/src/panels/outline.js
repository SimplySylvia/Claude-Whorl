import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { G, LAYERS, SAMPLE } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { severityIcon } from '../map/severity.js';
import { SEVERITIES, SEVERITY_NAMES, findingsAt, findingsBeneath, severityOf } from '../model/findings.js';
import { kids } from '../model/graph.js';
import { layout } from '../shell/frame.js';
import { showTab } from '../shell/tabs.js';

/* ================= OUTLINE (ARIA tree) ================= */
export const EXPANDED = new Set(SAMPLE ? ['n:system:pay', 'n:system:ow', 'g:f-checkout'] : []);

let treeFocus = 'n:system:' + (SAMPLE ? 'pay' : G.system?.nodes[0]?.id);

export let treeRows = [];

/** An imported name can't be assigned to, so other files set it here. */
export function putTreeFocus(v) {
  return (treeFocus = v);
}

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
    d = findingsAt(it.gid, it.nid),
    r = kids(n).length ? findingsBeneath(n) : null;
  const worst = d
    .map(f => severityOf(f).s)
    .concat(r ? (r.high ? ['high'] : r.med ? ['med'] : []) : [])
    .sort((a, b) => SEVERITIES.indexOf(b) - SEVERITIES.indexOf(a))[0];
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

export function drawOutline() {
  const rows = [];
  if (S.selNode) {
    const k = 'n:' + S.cur + ':' + S.selNode;
    if (
      k !== treeFocus &&
      (S.cur === 'system' || EXPANDED.has('g:' + S.cur) || [...EXPANDED].some(x => x.startsWith('g:' + S.cur + ':')))
    )
      treeFocus = k;
  }
  const walk = (it, lvl, seen) => {
    const k = treeKids(it),
      exp = EXPANDED.has(it.key);
    rows.push({ it, lvl, has: k.length > 0, exp });
    if (exp && !seen.has(it.gid + '|' + it.nid)) {
      const s2 = new Set(seen);
      s2.add(it.gid + '|' + it.nid);
      k.forEach(c => walk(c, lvl + 1, s2));
    }
  };
  G.system.nodes.forEach(n => walk({ type: 'n', gid: 'system', nid: n.id, key: 'n:system:' + n.id }, 1, new Set()));
  if (!rows.some(r => r.it.key === treeFocus)) treeFocus = rows[0].it.key;
  $('outline').innerHTML =
    `<p class="note">The map as a tree. Arrows move, Right opens, Enter shows it on the map.</p><ul role="tree" aria-label="Logic map outline" id="tree">${rows
      .map(r => {
        const L = itemLabel(r.it);
        return `<li role="treeitem" aria-level="${r.lvl}" ${r.has ? `aria-expanded="${r.exp}"` : ''} aria-selected="${r.it.key === treeFocus}" tabindex="${r.it.key === treeFocus ? 0 : -1}" data-key="${esc(r.it.key)}" style="padding-left:${(r.lvl - 1) * 18}px"><span class="ol"><span class="tw" aria-hidden="true">${r.has ? (r.exp ? '▾' : '▸') : ''}</span><span>${L.w ? severityIcon(L.w) + `<span class="sr">${SEVERITY_NAMES[L.w]} severity. </span>` : ''}</span><span class="lb">${esc(L.t)}${L.s ? `<small>${esc(L.s)}</small>` : ''}</span></span></li>`;
      })
      .join('')}</ul>`;
  treeRows = rows;
}

function onTreeKey(e) {
  const li = e.target.closest('[role=treeitem]');
  if (!li) return;
  const i = treeRows.findIndex(r => r.it.key === li.dataset.key),
    r = treeRows[i];
  let mv = null;
  if (e.key === 'ArrowDown') mv = treeRows[i + 1];
  else if (e.key === 'ArrowUp') mv = treeRows[i - 1];
  else if (e.key === 'ArrowRight') {
    if (r.has && !r.exp) {
      EXPANDED.add(r.it.key);
      drawOutline();
    } else mv = treeRows[i + 1];
  } else if (e.key === 'ArrowLeft') {
    if (r.exp) {
      EXPANDED.delete(r.it.key);
      drawOutline();
    } else {
      for (let j = i - 1; j >= 0; j--)
        if (treeRows[j].lvl < r.lvl) {
          mv = treeRows[j];
          break;
        }
    }
  } else if (e.key === 'Enter' || e.key === ' ') {
    showItem(r.it);
  } else return;
  e.preventDefault();
  if (mv) {
    treeFocus = mv.it.key;
    drawOutline();
  }
  const el = $('outline').querySelector(`[data-key="${CSS.escape(treeFocus)}"]`);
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

export function initOutline() {
  $('outline').addEventListener('keydown', onTreeKey);
}
