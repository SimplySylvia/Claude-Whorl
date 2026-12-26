/** Everything above the map, and the one function that brings all panels up to date. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { APP, BLAST, F, G, LAYERS, PLATFORM, TOP } from '../data/index.js';
import { severityNote } from '../map/severity.js';
import { svg } from '../map/surface.js';
import { isOpen, worstUnder } from '../model/findings.js';
import { above, depthOf, graphOf, layerName, parentsOf } from '../model/graph.js';
import { drawCode } from '../panels/code.js';
import { drawFindings } from '../panels/findings-list.js';
import { drawOutline } from '../panels/outline.js';
import { viewTabs } from '../views/modes.js';
import { icon24 } from './icons.js';
import { drawLegend } from './legend.js';
import { drawHeatKey, drawModuleKey } from './lens-keys.js';
import { drawMinimap } from './minimap.js';
import { placeSelectionBar } from './selection-bar.js';
import { drawTabs } from './tabs.js';
import { pastNote } from './timeline.js';

/** How many of the pictures that lead here are named. Hundreds of flows may run the same function. */
const MOST_SHARED = 6;

/**
 * Name the boxes the branch touches.
 *
 * Returns
 * -------
 * string
 *     The first four, the top layer's first, and how many more.
 */
function blastRadius() {
  const all = Object.entries(BLAST).flatMap(([gid, ids]) => ids.map(id => G[gid].nodes.find(n => n.id === id).label)),
    names = [...new Set(all)],
    more = names.length - 4;
  return (names.slice(0, 4).join(', ') || 'none') + (more > 0 ? ` and ${more} more` : '');
}

/** Draw everything around the map again. `render` draws the map itself. */
export function refresh() {
  const gr = graphOf(S.cur);
  drawCrumbs(gr);
  drawContext(gr);
  markLenses();
  drawBranch();
  $('vsegc').innerHTML =
    viewTabs() +
    pastNote() +
    `<span class="cap">${gr.lens ? '' : `layer ${depthOf(gr).join(' of ')} · `}${layerName(gr).toLowerCase()} · ${gr.nodes.length} box${gr.nodes.length === 1 ? '' : 'es'}</span>`;
  drawMinimap();
  drawLegend();
  drawCode();
  drawOutline();
  drawFindings();
  drawTabs();
  placeSelectionBar();
  fitCrumbs();
}

/** Keep a long way down clear of the buttons on the right, and show its end. */
export function fitCrumbs() {
  $('tl').style.maxWidth = S.mobile ? '' : `calc(100% - ${$('tr').offsetWidth + 36}px)`;
  $('crumbs').scrollLeft = 1e5;
}

/**
 * Draw the way from the top to this picture, and the layers.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The current picture.
 */
function drawCrumbs(gr) {
  const last = S.trail.length - 1,
    down = icon24('down', 14),
    goTo = 'data-sys aria-haspopup="menu"',
    place = G.system ? 'system' : 'folder',
    name = id => `<b>${esc(G[id].title)}</b><span class="lyr">${layerName(G[id])}</span>`;
  const crumb = (id, i) => {
    if (!last)
      return `<button class="sysdd" ${goTo} aria-label="${esc(G[id].title)}: go to a ${place} or map" title="Go to a ${place} or map">${name(id)}${down}</button>`;
    const menu = `<button class="sysb" ${goTo} aria-label="Go to a ${place} or map" title="Go to a ${place} or map">${down}</button>`;
    return (i === last ? name(id) : `<button data-trail="${i}">${esc(G[id].title)}</button>`) + (i ? '' : menu);
  };
  $('crumbs').innerHTML = S.trail.map(crumb).join(icon24('chev', 14));
  $('bTitle').innerHTML =
    `<b>${esc(gr.title)}</b><small>${layerName(gr)}${gr.lens ? '' : ` · layer ${depthOf(gr).join(' of ')}`} ${icon24('down', 12)}</small>`;
  $('bUp').disabled = !above();
  const top = PLATFORM ? `<button data-place="${PLATFORM}" aria-current="${gr.layer < 0}">Platform</button>` : '';
  $('levels').innerHTML = top + LAYERS.map((name, layer) => {
    const at = S.trail.findIndex(id => G[id].layer === layer);
    if (gr.layer < 0 && !layer) return `<button data-place="${TOP}" aria-current="false">${name}</button>`;
    return `<button data-trail="${at}" aria-current="${gr.layer === layer}" ${at < 0 ? 'disabled title="Open a box to reach this layer"' : ''}>${name}</button>`;
  }).join('');
}

/**
 * Say where this picture comes from: its entry point, the boxes that share it, and the flows beside it.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The current picture.
 */
function drawContext(gr) {
  const labelOf = p => {
      const { label } = G[p.g].nodes.find(n => n.id === p.n);
      // On a flow or a file, the box has this picture's own name.
      return esc(label === gr.title ? G[p.g].title : label);
    },
    from = p => S.from?.g === p.g && S.from.n === p.n,
    parents = parentsOf[S.cur] ?? [],
    via = G[S.from?.g]?.nodes.find(n => n.id === S.from.n),
    parts = [`<span>${!S.mobile && gr.lens ? layerName(gr) : ''}</span>`];
  if (gr.note) parts.push(`<span>${esc(gr.note)}</span>`);
  if (gr.seed) parts.push(`<span>${gr.lens === 'index' ? '' : 'seeded from '}${esc(gr.seed)}</span>`);
  if (parents.length > 1) {
    parts.push(`<span>shared by ${parents.length}:</span>`);
    const shown = parents.filter((p, i) => i < MOST_SHARED || from(p));
    for (const p of shown)
      parts.push(
        `<button data-from="${p.g}|${p.n}" aria-pressed="${from(p)}">${labelOf(p)}</button>`,
      );
    if (shown.length < parents.length) parts.push(`<span>and ${parents.length - shown.length} more</span>`);
  }
  if (via?.flows?.length > 1) {
    parts.push(`<span>${gr.name ? '' : 'flows '}from ${esc(via.label)}:</span>`);
    for (const id of via.flows)
      parts.push(`<button data-sib="${id}" aria-pressed="${id === S.cur}">${severityNote(worstUnder(id))}${esc(G[id].title)}</button>`);
  }
  $('tag').innerHTML = parts.join('');
}

/** Show on the buttons and the map which lenses are on. */
function markLenses() {
  $('bMod').setAttribute('aria-pressed', S.mod);
  $('bOnly').setAttribute('aria-pressed', S.only);
  $('bHeat').setAttribute('aria-pressed', !!S.heat);
  svg.classList.toggle('modon', !!S.mod);
  svg.classList.toggle('modf', !!(S.mod && S.modF));
  svg.classList.toggle('heaton', !!S.heat);
  drawModuleKey();
  drawHeatKey();
}

/** Compare the branch with main: what is new, what is fixed, and what it touches. */
function drawBranch() {
  const open = F.filter(isOpen),
    fresh = open.filter(f => f.isNew).length,
    fixed = F.filter(f => f.branchFixed).length,
    base = esc(APP.base);
  $('banner').classList.toggle('on', S.diff);
  $('banner').innerHTML =
    `<span><span class="pill new">${fresh} new</span> <span class="pill fixed">${fixed} fixed</span> ${open.length - fresh} unchanged</span>` +
    `<span>Blast radius: ${esc(blastRadius())}</span><span class="note">⑂ touched by this branch. Green: part of a new finding.</span>`;
  $('bDiff').hidden = !APP.branch;
  $('bDiff').setAttribute('aria-pressed', S.diff);
  $('bDiff').innerHTML =
    icon24('git', 15) +
    `<span>${S.diff ? `${esc(APP.branch?.split('/').at(-1))} vs ${base}` : `Compare with ${base}`}</span>`;
  $('repo').textContent =
    APP.name.toLowerCase() +
    (APP.commit ? ` @ ${APP.commit.slice(0, 7)}` : '') +
    (APP.branch ? ` · ${APP.branch}${S.diff ? ` vs ${APP.base}` : ''}` : '');
}
