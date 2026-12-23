import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { APP, BLAST, F, G, LAYERS } from '../data/index.js';
import { svg } from '../map/surface.js';
import { isOpen } from '../model/findings.js';
import { graphOf, layerName, parentsOf } from '../model/graph.js';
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

/* ================= CHROME AROUND THE MAP ================= */
/** The boxes this branch touches, by name, the top layer's first. */
function blastRadius() {
  const all = Object.entries(BLAST).flatMap(([gid, ids]) => ids.map(id => G[gid].nodes.find(n => n.id === id).label)),
    names = [...new Set(all)],
    more = names.length - 4;
  return (names.slice(0, 4).join(', ') || 'none') + (more > 0 ? ` and ${more} more` : '');
}

export function refresh() {
  const gr = graphOf(S.cur);
  $('crumbs').innerHTML = S.trail
    .map(
      (id, i) =>
        (i === 0 && S.trail.length === 1
          ? `<button class="sysdd" data-sys aria-haspopup="menu" aria-label="${esc(G[id].title)}: go to a system or map" title="Go to a system or map"><b>${esc(G[id].title)}</b><span class="lyr">${layerName(G[id])}</span>${icon24('down', 14)}</button>`
          : (i === S.trail.length - 1
              ? `<b>${esc(G[id].title)}</b><span class="lyr">${layerName(G[id])}</span>`
              : `<button data-trail="${i}">${esc(G[id].title)}</button>`) +
            (i === 0
              ? `<button class="sysb" data-sys aria-haspopup="menu" aria-label="Go to a system or map" title="Go to a system or map">${icon24('down', 14)}</button>`
              : '')) + (i < S.trail.length - 1 ? icon24('chev', 14) : ''),
    )
    .join('');
  $('crumbs').scrollLeft = 1e5;
  $('bTitle').innerHTML =
    `<b>${esc(gr.title)}</b><small>${layerName(gr)}${gr.lens ? '' : ` · layer ${gr.layer + 1} of 4`} ${icon24('down', 12)}</small>`;
  $('bUp').disabled = S.trail.length < 2;
  $('levels').innerHTML = LAYERS.map((l, i) => {
    const ti = S.trail.findIndex(t => G[t].layer === i);
    return `<button data-trail="${ti}" aria-current="${gr.layer === i}" ${ti < 0 ? 'disabled title="Open a box to reach this layer"' : ''}>${l}</button>`;
  }).join('');
  let tag = `<span>${!S.mobile && gr.lens ? layerName(gr) : ''}</span>`;
  if (gr.seed) tag += `<span>seeded from ${esc(gr.seed)}</span>`;
  const ps = parentsOf[S.cur] || [];
  if (ps.length > 1)
    tag +=
      `<span>shared by ${ps.length}:</span>` +
      ps
        .map(
          p =>
            `<button data-from="${p.g}|${p.n}" aria-pressed="${S.from && S.from.n === p.n}">${esc(G[p.g].nodes.find(n => n.id === p.n).label)}</button>`,
        )
        .join('');
  const fromN = S.from && G[S.from.g] ? G[S.from.g].nodes.find(n => n.id === S.from.n) : null;
  if (fromN && fromN.flows && fromN.flows.length > 1 && gr.layer === 1)
    tag +=
      `<span>flows from ${esc(fromN.label)}:</span>` +
      fromN.flows
        .map(fl => `<button data-sib="${fl}" aria-pressed="${fl === S.cur}">${esc(G[fl].title)}</button>`)
        .join('');
  $('tag').innerHTML = tag;
  $('bMod').setAttribute('aria-pressed', S.mod);
  svg.classList.toggle('modon', !!S.mod);
  svg.classList.toggle('modf', !!(S.mod && S.modF));
  drawModuleKey();
  $('bOnly').setAttribute('aria-pressed', S.only);
  $('bHeat').setAttribute('aria-pressed', !!S.heat);
  svg.classList.toggle('heaton', !!S.heat);
  drawHeatKey();
  $('bDiff').setAttribute('aria-pressed', S.diff);
  $('banner').classList.toggle('on', S.diff);
  const open = F.filter(isOpen),
    fresh = open.filter(f => f.isNew).length;
  $('banner').innerHTML =
    `<span><span class="pill new">${fresh} new</span> <span class="pill fixed">${F.filter(f => f.branchFixed).length} fixed</span> ${open.length - fresh} unchanged</span><span>Blast radius: ${esc(blastRadius())}</span><span class="note">⑂ touched by this branch. Green: part of a new finding.</span>`;
  $('bDiff').hidden = !APP.branch;
  $('bDiff').innerHTML = S.diff
    ? `${icon24('git', 15)}<span>${esc(APP.branch?.split('/').at(-1))} vs ${esc(APP.base)}</span>`
    : `${icon24('git', 15)}<span>Compare with ${esc(APP.base)}</span>`;
  $('repo').textContent =
    `${APP.name.toLowerCase()}${APP.commit ? ' @ ' + APP.commit : ''}` +
    (APP.branch ? ` · ${APP.branch}${S.diff ? ' vs ' + APP.base : ''}` : '');
  $('vsegc').innerHTML =
    viewTabs() +
    `<span class="cap">${gr.lens ? '' : `layer ${gr.layer + 1} of 4 · `}${layerName(gr).toLowerCase()} · ${gr.nodes.length} boxes</span>`;
  drawMinimap();
  drawLegend();
  drawCode();
  drawOutline();
  drawFindings();

  drawTabs();
  placeSelectionBar();
}
