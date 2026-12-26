/** Search and commands. */

import { $, MODK, esc } from '../core/dom.js';
import { copy } from '../core/messages.js';
import { S } from '../core/state.js';
import { APP, F, G, PLAY } from '../data/index.js';
import { fit, fitView, putFitView, tween } from '../map/camera.js';
import { goToBox, up } from '../map/navigate.js';
import { severityIcon } from '../map/severity.js';
import { svg } from '../map/surface.js';
import { SEVERITIES, severityOf, status, visible } from '../model/findings.js';
import { layerName } from '../model/graph.js';
import { saidName } from '../model/names.js';
import { mermaid } from '../model/mermaid.js';
import { selectFinding } from '../panels/finding-actions.js';
import { showOutline } from '../panels/outline.js';
import { showIntegrations } from '../views/integrations.js';
import { setMode } from '../views/modes.js';
import { playOpen } from '../views/play.js';
import { layout } from './frame.js';
import { closeMenus } from './menus.js';
import { showShortcuts } from './shortcuts.js';
import { openConsole, showTab } from './tabs.js';
import { setWheelZoom, togglePhonePreview } from './toolbar.js';
import { tour } from './tour.js';
import { toggleWireMenu } from './wire-menu.js';
import { zoomTo, zoomToSelection } from './zoom.js';

/**
 * List every command. The play-throughs among them change with the map.
 *
 * Returns
 * -------
 * Array<Array>
 *     The name, the shortcut and what it does, of each.
 */
const commands = () => [
  [
    'Zoom to fit',
    '⇧1',
    () => {
      putFitView(fit());
      tween(fitView, 200);
    },
  ],
  ['Zoom to selection', '⇧2', zoomToSelection],
  ['Zoom to 100%', '⇧0', () => zoomTo(1)],
  ['Up one layer', 'Esc', () => up()],
  ...(APP.branch ? [['Branch diff: compare with main', '', () => $('bDiff').click()]] : []),
  ['Findings only', 'F', () => $('bOnly').click()],
  ['Health heat map', 'T', () => $('bHeat').click()],
  ['Module lens', '', () => $('bMod').click()],
  ['Wires: show or hide kinds', 'W', () => toggleWireMenu(true)],
  ...['dots', 'grid', 'plain'].map(v => [
    'Canvas pattern: ' + v,
    '',
    () => document.querySelector(`[data-bg=${v}]`).click(),
  ]),
  ...['neutral', 'paper', 'slate', 'blueprint'].map(v => [
    'Canvas colour: ' + v,
    '',
    () => document.querySelector(`[data-bgc=${v}]`).click(),
  ]),
  ['View: Logic', '1', () => setMode('logic')],
  ['View: Runtime', '2', () => setMode('runtime')],
  ['View: Data', '3', () => setMode('data')],
  ['View: State machines', '4', () => setMode('states')],
  ...Object.entries(PLAY).map(([id, { title }]) => ['Play through: ' + title, '', () => playOpen(id)]),
  ['Integrations', '', () => showIntegrations()],
  ...['dark', 'light', 'system'].map(v => [
    'Theme: ' + v,
    '',
    () => document.querySelector(`[data-theme-set=${v}]`).click(),
  ]),
  ['Show layers panel', 'O', showOutline],
  ['What Claude sees', '`', () => openConsole()],
  ['Show code', '', () => showTab('code')],
  [
    'Toggle inspector',
    'I',
    () => {
      S.rp = !S.rp;
      layout(true);
    },
  ],
  ['Copy Mermaid for this layer', '', () => copy(mermaid(), 'Mermaid for this layer')],
  ['Phone preview', '', () => togglePhonePreview()],
  [
    'Hide interface',
    MODK + '\\',
    () => {
      S.bare = !S.bare;
      layout(true);
    },
  ],
  ['Keyboard shortcuts', '?', () => showShortcuts()],
  ['Start the tour', '', () => tour(0)],
  ['Scroll wheel zooms (instead of pans)', '', () => setWheelZoom(!S.wheelZoom)],
];

/** What had the focus before, to give it back. */
let lastFocus = null;

/** Open the search. */
export function openPalette() {
  closeMenus();
  lastFocus = document.activeElement;
  $('pal').hidden = false;
  $('q').value = '';
  search();
  $('q').focus();
}

/** Close it, and give the focus back. */
export function closePalette() {
  $('pal').hidden = true;
  $('sbox').setAttribute('aria-expanded', 'false');
  (lastFocus && lastFocus.isConnected ? lastFocus : svg).focus?.({ preventScroll: true });
}

/** Every box on the map, ready to search. */
const BOX_INDEX = [];

/** What the search found. */
let matches = [];

/** Which of them is chosen, by its number. */
let chosen = 0;

/**
 * Find what fits the text: boxes, findings and commands.
 *
 * Parameters
 * ----------
 * q : string
 *     The text, in small letters. With none, it gives the worst findings and a few commands.
 *
 * Returns
 * -------
 * Array<Object>
 *     At most 12, the ones that begin with the text first. An item with only `h` is a heading.
 */
function paletteItems(q) {
  const fs = F.filter(f => visible(f)).map(f => ({
    k: 'Finding',
    f: f.id,
    t: f.title,
    s: `${f.rule} · ${f.file} · ${status(f)}`,
    sv: severityOf(f).s,
  }));
  const cs = commands().map(c => ({ k: 'Command', t: c[0], s: '', kb: c[1], run: c[2] }));
  if (!q)
    return [
      { h: 'Open findings' },
      ...fs
        .filter(x => status(F.find(f => f.id === x.f)) === 'open')
        .sort((a, b) => SEVERITIES.indexOf(b.sv) - SEVERITIES.indexOf(a.sv))
        .slice(0, 4),
      { h: 'Commands' },
      ...cs.slice(0, 6),
    ];
  const all = [...BOX_INDEX, ...fs, ...cs].filter(x => (x.t + ' ' + x.s).toLowerCase().includes(q));
  return all
    .sort(
      (a, b) =>
        b.t.toLowerCase().startsWith(q) - a.t.toLowerCase().startsWith(q) ||
        (a.gid && b.gid ? G[a.gid].layer - G[b.gid].layer : 0),
    )
    .slice(0, 12);
}

/** Search for what was typed, and list what fits. */
function search() {
  const q = $('q').value.trim().toLowerCase(),
    items = paletteItems(q);
  matches = items.filter(x => !x.h);
  chosen = 0;
  let i = 0;
  $('results').innerHTML = matches.length
    ? items
        .map(x =>
          x.h
            ? `<li class="grp2" role="presentation">${x.h}</li>`
            : `<li role="option" id="r${i}" aria-selected="${i === chosen}" data-ri="${i++}"><span class="k">${x.k}</span>${x.sv ? severityIcon(x.sv) : ''}<span class="tx">${esc(x.t)}${x.s ? `<small>${esc(x.s)}</small>` : ''}</span>${x.kb ? `<kbd>${esc(x.kb)}</kbd>` : ''}</li>`,
        )
        .join('')
    : '<li role="option" aria-disabled="true">No match. Try a function, file, rule (WH012) or command.</li>';
  $('sbox').setAttribute('aria-expanded', 'true');
  $('q').setAttribute('aria-activedescendant', 'r' + chosen);
}

/**
 * Run a command, or go to a finding or a box.
 *
 * Parameters
 * ----------
 * i : number
 *     Its number in the list.
 */
function pick(i) {
  const r = matches[i];
  if (!r) return;
  closePalette();
  if (r.run) r.run();
  else if (r.f) selectFinding(r.f);
  else {
    goToBox(r.gid, r.nid);
    svg.focus({ preventScroll: true });
  }
}

/** Show which one is chosen. */
function markChosen() {
  $('results')
    .querySelectorAll('[data-ri]')
    .forEach((li, i) => li.setAttribute('aria-selected', i === chosen));
  $('q').setAttribute('aria-activedescendant', 'r' + chosen);
  $('r' + chosen)?.scrollIntoView({ block: 'nearest' });
}

/** Open the search with its button, and close it with a click outside. */
export function initPaletteFrame() {
  $('pal').addEventListener('pointerdown', e => {
    if (e.target.id === 'pal') closePalette();
  });
  $('bSearch').onclick = openPalette;
}

/** List every box on the map. */
export function indexBoxes() {
  BOX_INDEX.length = 0;
  for (const [gid, gr] of Object.entries(G))
    for (const n of gr.nodes)
      BOX_INDEX.push({
        k: 'Box',
        gid,
        nid: n.id,
        t: n.label,
        s: `${saidName(n) ? `Claude: ${saidName(n)} · ` : ''}${layerName(gr)} · ${gr.title}${gr.file ? ' · ' + gr.file : ''}${n.sub ? ' · ' + n.sub : ''}`,
      });
}

/** List every box, and listen to the search field. */
export function initPalette() {
  indexBoxes();
  $('q').addEventListener('input', search);
  $('q').addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      chosen = (chosen + (e.key === 'ArrowDown' ? 1 : -1) + matches.length) % Math.max(1, matches.length);
      markChosen();
    } else if (e.key === 'Enter') {
      e.preventDefault();
      pick(chosen);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      closePalette();
    }
  });
  $('results').addEventListener('click', e => {
    const li = e.target.closest('[data-ri]');
    if (li) pick(+li.dataset.ri);
  });
}
