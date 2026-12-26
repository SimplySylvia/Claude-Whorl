/** Every click on something with a `data-` name, anywhere on the page. */

import { $, app } from '../core/dom.js';
import { copy } from '../core/messages.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { enter, goToBox, setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { world } from '../map/surface.js';
import { boxesIn } from '../model/findings.js';
import { defaultTrail } from '../model/graph.js';
import { drawConsole } from '../panels/console.js';
import { drawDetail } from '../panels/detail.js';
import { pickFinding, runAction } from '../panels/finding-actions.js';
import { drawFindings } from '../panels/findings-list.js';
import { EXPANDED, drawOutline, putTreeFocus, showItem, treeRows } from '../panels/outline.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus, openSystemMenu } from '../shell/menus.js';
import { openMachine, setMode } from '../views/modes.js';
import { playOpen } from '../views/play.js';

/** Draw the map and the panels again. */
const redraw = () => {
  render();
  refresh();
};

/**
 * Get the chosen finding.
 *
 * Returns
 * -------
 * Object|undefined
 *     The finding.
 */
const picked = () => F.find(f => f.id === S.sel);

/** What a click does, by the name after `data-`. Each gets the element's data, and the event. */
const CLICKS = {
  trail({ trail: at }) {
    const i = +at;
    if (i < 0 || i >= S.trail.length - 1) return;
    setGraph(S.trail[i], { trail: S.trail.slice(0, i + 1), keepFrom: true });
  },
  place: ({ place: gid }) => setGraph(gid),
  f: ({ f: id }) => pickFinding(id),
  go: ({ go: to }) => goToBox(...to.split(':')),
  enter: ({ enter: id, into }) => enter(id, into),
  stack({ stack: gid }) {
    const [first = null] = boxesIn(picked(), gid) ?? [];
    setGraph(gid, { node: first });
  },
  step({ step: i }) {
    const [gid, id] = picked().path[+i];
    S.step = +i;
    if (S.cur !== gid) setGraph(gid);
    else redraw();
    const el = world.querySelector(`.n[data-id="${CSS.escape(id)}"]`);
    if (!el) return;
    el.classList.add('pulse');
    setTimeout(() => el.classList.remove('pulse'), 3200);
  },
  tab({ tab }) {
    S.tab = tab;
    drawFindings();
  },
  fk({ fk: field, fv: value }) {
    S.fs[field] = S.fs[field] === value ? null : value;
    drawFindings();
  },
  inview() {
    S.fs.inview = !S.fs.inview;
    drawFindings();
  },
  group() {
    S.group = S.group === 'rule' ? 'place' : 'rule';
    drawFindings();
  },
  q({ q: i }) {
    S.askA = +i;
    drawDetail();
  },
  dt({ dt: tab }) {
    if (tab === 'toggle') {
      S.cons = false;
      return layout(true);
    }
    drawConsole();
  },
  sib: ({ sib: gid }) => setGraph(gid, { trail: [...S.trail.slice(0, -1), gid], keepFrom: true }),
  from({ from }) {
    const [g, n] = from.split('|');
    S.from = { g, n };
    S.trail = [...defaultTrail(g), S.cur];
    redraw();
  },
  key({ key }, e) {
    const row = treeRows.find(r => r.it.key === key);
    putTreeFocus(key);
    if (!row) return;
    const fold = row.has && e.target.closest('.tw');
    if (fold) row.exp ? EXPANDED.delete(key) : EXPANDED.add(key);
    drawOutline();
    if (!fold && e.detail >= 2) showItem(row.it);
  },
  act: ({ act: name }) => runAction(name),
  mode: ({ mode }) => setMode(mode),
  sm: ({ sm: at }) => (at === 'index' ? setMode('states') : openMachine(...at.split('|'))),
  play: ({ play: id }) => playOpen(id),
  sys() {
    const menu = $('ctx');
    if (!menu.hidden && menu.dataset.sys) return closeMenus();
    const crumbs = $('crumbs').getBoundingClientRect(),
      page = app.getBoundingClientRect();
    openSystemMenu(Math.max(12, crumbs.left - page.left - 8), crumbs.bottom - page.top + 14);
    menu.dataset.sys = '1';
  },
  copy: () =>
    copy('service:shopfront-payments resource_name:"POST /checkout" @duration:>3s env:prod', 'the Datadog query'),
};
/** A selector for all of them. */
const CLICKABLE = Object.keys(CLICKS)
  .map(name => `[data-${name}]`)
  .join();

/** Listen for clicks. The nearest element with one of these names decides. */
export function initClicks() {
  document.addEventListener('click', e => {
    const data = e.target.closest(CLICKABLE)?.dataset,
      name = data && Object.keys(CLICKS).find(name => data[name] !== undefined);
    if (name) CLICKS[name](data, e);
  });
}
