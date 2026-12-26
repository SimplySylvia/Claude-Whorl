/** The map as a tree, for the keyboard and for screen readers. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { G, LAYERS, PLATFORM, SAMPLE, TOP } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { severityIcon } from '../map/severity.js';
import { SEVERITIES, SEVERITY_NAMES, findingsAt, findingsBeneath, severityOf } from '../model/findings.js';
import { kids } from '../model/graph.js';
import { saidName } from '../model/names.js';
import { layout } from '../shell/frame.js';
import { showTab } from '../shell/tabs.js';

/** The keys of the rows that are open. */
export const EXPANDED = new Set(SAMPLE ? ['n:system:pay', 'n:system:ow', 'g:f-checkout'] : []);

/** The key of the row that has the focus. */
let treeFocus = `n:${TOP}:` + (SAMPLE ? 'pay' : G[TOP].nodes[0]?.id);

/** The rows as they were last drawn, top to bottom. */
export let treeRows = [];

/**
 * Move the focus to a row, without drawing. An imported name can't be assigned to, so the other files set it here.
 *
 * Parameters
 * ----------
 * v : string
 *     The row's key.
 *
 * Returns
 * -------
 * string
 *     The same.
 */
export function putTreeFocus(v) {
  return (treeFocus = v);
}

/**
 * List the rows below a row.
 *
 * Parameters
 * ----------
 * item : Object
 *     A row: a picture (`type` g) or a box (`type` n).
 *
 * Returns
 * -------
 * Array<Object>
 *     The boxes on a picture, or the pictures a box opens.
 */
function treeKids(item) {
  const out = [];
  if (item.type === 'g') {
    for (const n of G[item.gid].nodes)
      out.push({ type: 'n', gid: item.gid, nid: n.id, key: 'n:' + item.gid + ':' + n.id });
  } else {
    const n = G[item.gid].nodes.find(m => m.id === item.nid);
    if (!n.runs) for (const c of kids(n)) out.push({ type: 'g', gid: c, key: 'g:' + c + ':' + item.key });
  }
  return out;
}

/**
 * Write a row.
 *
 * Parameters
 * ----------
 * it : Object
 *     A row.
 *
 * Returns
 * -------
 * Object
 *     `t`, its name, `s`, the note beside it, and `w`, its worst finding.
 */
function itemLabel(it) {
  if (it.type === 'g') {
    const gr = G[it.gid];
    return { t: `${gr.name ?? LAYERS[gr.layer]}: ${gr.title}`, s: gr.seed || gr.file || '' };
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
      saidName(n) && `Claude: ${saidName(n)}`,
      n.sub,
      d.length ? `${d.length} finding${d.length > 1 ? 's' : ''} here` : '',
      r && r.high + r.med ? `${r.high} high, ${r.med} medium beneath` : '',
    ]
      .filter(Boolean)
      .join(' · '),
    w: worst,
  };
}

/** Draw the tree. It follows the box selected on the map, while its picture is open in the tree. */
export function drawOutline() {
  const rows = [];
  if (S.selNode) {
    const k = 'n:' + S.cur + ':' + S.selNode;
    if (
      k !== treeFocus &&
      (S.cur === TOP || EXPANDED.has('g:' + S.cur) || [...EXPANDED].some(x => x.startsWith('g:' + S.cur + ':')))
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
  G[TOP].nodes.forEach(n => walk({ type: 'n', gid: TOP, nid: n.id, key: `n:${TOP}:${n.id}` }, 1, new Set()));
  if (PLATFORM) walk({ type: 'g', gid: PLATFORM, key: `g:${PLATFORM}` }, 1, new Set());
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

/**
 * Move through the tree with the arrow keys, and open or show a row.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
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

/**
 * Show a row on the map.
 *
 * Parameters
 * ----------
 * it : Object
 *     The row.
 */
export function showItem(it) {
  if (it.type === 'g') setGraph(it.gid);
  else setGraph(it.gid, { node: it.nid });
}

/** Open the tree, which is a tab of the sheet on a phone. */
export function showOutline() {
  if (S.mobile) {
    showTab('layers', { snap: 'half' });
    return;
  }
  S.lp = true;
  layout(true);
}

/** Listen to the keyboard in the tree. */
export function initOutline() {
  $('outline').addEventListener('keydown', onTreeKey);
}
