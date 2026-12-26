/** Every shortcut. `shell/shortcuts.js` lists them for the person. */

import { $, reducedMotion } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { fit, fitView, putFitView, tween } from '../map/camera.js';
import { enter, up, zoomAt } from '../map/navigate.js';
import { render } from '../map/render.js';
import { svg, world } from '../map/surface.js';
import { graphOf, kids } from '../model/graph.js';
import { drawConsole } from '../panels/console.js';
import { pickFinding } from '../panels/finding-actions.js';
import { shownFindings } from '../panels/findings-list.js';
import { showOutline } from '../panels/outline.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';
import { closePalette, openPalette } from '../shell/palette.js';
import { showShortcuts } from '../shell/shortcuts.js';
import { drawTabs, openConsole } from '../shell/tabs.js';
import { filmStop, toggleTimeline } from '../shell/timeline.js';
import { tour } from '../shell/tour.js';
import { viewCentre, zoomTo, zoomToSelection } from '../shell/zoom.js';
import { MODES, setMode } from '../views/modes.js';
import { stepMark } from '../views/past.js';
import { playClose, playGo, playOpen, playToggle } from '../views/play.js';

/**
 * Tell whether an event happened inside something.
 *
 * Parameters
 * ----------
 * e : Event
 *     The event.
 * selector : string
 *     What to look for.
 *
 * Returns
 * -------
 * boolean
 *     Whether it did.
 */
const inside = (e, selector) => !!e.target.closest?.(selector);

/** Hide everything but the map, or bring it back. */
const toggleInterface = () => {
  S.bare = !S.bare;
  layout(true);
};

/**
 * Pick the pointer's tool.
 *
 * Parameters
 * ----------
 * tool : string
 *     `select` or `hand`.
 */
const setTool = tool => {
  S.tool = tool;
  layout();
};

/**
 * Press a button on the page.
 *
 * Parameters
 * ----------
 * id : string
 *     Its id.
 */
const press = id => $(id).click();

/**
 * Go one commit further on the timeline, and stop the film.
 *
 * Parameters
 * ----------
 * by : number
 *     1 for the older one, -1 for the newer one.
 */
function walk(by) {
  if (S.marks.length < 2) return;
  filmStop();
  stepMark(by);
}

/** What a single key does, when nothing else wants it. */
const KEYS = {
  '?': () => showShortcuts(),
  '`': () => {
    if (S.mobile) return openConsole();
    S.cons = !S.cons;
    layout(true);
    drawConsole();
  },
  '[': () => stepFinding(-1),
  ']': () => stepFinding(1),
  o: () => {
    if (S.mobile) return showOutline();
    S.lp = !S.lp;
    layout(true);
  },
  i: () => {
    S.rp = !S.rp;
    layout(true);
  },
  l: () => toggleTimeline(),
  ',': () => walk(1),
  '.': () => walk(-1),
  m: () => press('bMiniT'),
  f: () => press('bOnly'),
  t: () => press('bHeat'),
  v: () => setTool('select'),
  h: () => setTool('hand'),
  p: () => (S.play ? playToggle() : playOpen()),
  ...Object.fromEntries(MODES.map(([mode, , key]) => [key, () => setMode(mode)])),
};

/** What a key does while the player is open. */
const PLAY_KEYS = {
  ' ': () => playToggle(),
  Home: () => playGo(0),
  End: () => playGo(1e9),
};

/**
 * Decide what a key does. The first of these takes it: Escape, a menu, a chord, the player, the hand, the selected
 * box, a single key.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
function onKey(e) {
  if (['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'Escape') return onEscape(e);
  if (inside(e, '.menu') || onChord(e) || e.ctrlKey || e.metaKey || e.altKey) return;
  if (S.play && onPlayKey(e)) return;
  if (e.key === ' ' && !inside(e, '.n,button,a,summary,[role=treeitem]')) return holdHand(e);
  if (e.key === 'Enter' && S.selNode && !inside(e, 'button,.n,[role=treeitem],summary')) return enter(S.selNode);
  KEYS[e.key.toLowerCase()]?.();
}

/**
 * Close the topmost thing that is open, or else step back: the selection first, then a layer.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
function onEscape(e) {
  if ($('dlg').classList.contains('on')) return $('dlg').classList.remove('on');
  if (!$('pal').hidden) return closePalette();
  if (S.rpFull) {
    S.rpFull = false;
    layout(false);
    return drawTabs();
  }
  if (['ctx', 'appm', 'zmenu', 'cvmenu'].some(id => !$(id).hidden)) return closeMenus();
  if (!$('tour').hidden) return tour(99);
  if (S.play) return playClose();
  if (S.bare) return toggleInterface();
  if (inside(e, '.panel') && !inside(e, '#board')) return;
  e.preventDefault();
  if (S.selNode) {
    S.selNode = null;
    render();
    return refresh();
  }
  goUp();
}

/** Go up a layer, and put the focus on the map once it is there. */
function goUp() {
  up();
  setTimeout(focusFirstBox, reducedMotion ? 0 : 600);
}

/** Put the focus on the map's current box. */
const focusFirstBox = () => world.querySelector('.n[tabindex="0"]')?.focus();

/**
 * Run a shortcut of several keys: search, hide the interface, or zoom.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 *
 * Returns
 * -------
 * boolean
 *     Whether it was one.
 */
function onChord(e) {
  const mod = e.ctrlKey || e.metaKey,
    zoomKey = { '=': 1.3, '+': 1.3, '-': 1 / 1.3 }[e.key];
  let run = null;
  if (e.key === '/' || (mod && e.key === 'k')) run = $('pal').hidden ? openPalette : closePalette;
  else if (mod && e.key === '\\') run = toggleInterface;
  else if (mod && zoomKey) run = () => zoomAt(...viewCentre(), zoomKey);
  else if (e.shiftKey && !mod)
    run = {
      Digit1: () => {
        putFitView(fit());
        tween(fitView, 200);
      },
      Digit2: zoomToSelection,
      Digit0: () => zoomTo(1),
    }[e.code];
  if (!run) return false;
  e.preventDefault();
  run();
  return true;
}

/**
 * Run a key of the player.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 *
 * Returns
 * -------
 * boolean
 *     Whether it was one.
 */
function onPlayKey(e) {
  // A button of the player has no use for the arrows. The player opens with the focus on one, so they have to work there.
  if (inside(e, 'button,select,a,summary,input') && (e.key === ' ' || !inside(e, '.player button'))) return false;
  if (e.key === ' ') e.preventDefault();
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  if (step && !inside(e, '.n')) playGo(S.play.i + step);
  else if (PLAY_KEYS[e.key]) PLAY_KEYS[e.key]();
  else return false;
  return true;
}

/**
 * Use the hand while Space is down.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
function holdHand(e) {
  e.preventDefault();
  S.space = true;
  $('board').classList.add('space');
}

/**
 * Go to the next or the last finding in the list.
 *
 * Parameters
 * ----------
 * by : number
 *     1 or -1.
 */
function stepFinding(by) {
  const list = shownFindings();
  if (!list.length) return;
  const at = list.findIndex(f => f.id === S.sel);
  pickFinding(list[(at + by + list.length) % list.length].id);
}

/** Listen for keys anywhere on the page. */
export function initKeyboard() {
  document.addEventListener('keydown', onKey);
  document.addEventListener('keyup', e => {
    if (e.key !== ' ' || !S.space) return;
    S.space = false;
    $('board').classList.remove('space');
  });
}

/**
 * Run a key pressed on the map itself: go up, zoom, open a box, or move to the next one.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
function onMapKey(e) {
  if (e.key === 'Backspace') {
    e.preventDefault();
    return goUp();
  }
  const zoomKey = { '=': 1.3, '+': 1.3, '-': 1 / 1.3 }[e.key];
  if (zoomKey) return zoomAt(svg.clientWidth / 2, svg.clientHeight / 2, zoomKey);
  const at = e.target.closest('.n'),
    n = at && graphOf(S.cur).nodes.find(m => m.id === at.dataset.id);
  if (!n) return;
  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault();
    return openOrSelect(n);
  }
  const direction = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
  if (!direction) return;
  e.preventDefault();
  const next = neighbour(n, direction);
  if (next) focusBox(next.id);
}

/**
 * Open a box, or select it when there is nothing inside.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box.
 */
function openOrSelect(n) {
  if (kids(n).length) {
    enter(n.id);
    setTimeout(focusFirstBox, reducedMotion ? 0 : 700);
    return;
  }
  S.selNode = n.id;
  render();
  refresh();
  world.querySelector(`.n[data-id="${CSS.escape(n.id)}"]`)?.focus();
}

/**
 * Find the nearest box in a direction.
 *
 * Parameters
 * ----------
 * from : Object
 *     The box to start at.
 * direction : Array<number>
 *     Which way: x and y, each -1, 0 or 1.
 *
 * Returns
 * -------
 * Object|undefined
 *     The box. One to the side counts as further away than one straight ahead.
 */
function neighbour(from, [dx, dy]) {
  const [nearest] = graphOf(S.cur)
    .nodes.filter(n => n !== from)
    .map(n => {
      const x = n.x - from.x,
        y = n.y - from.y,
        ahead = x * dx + y * dy;
      return { n, ahead, score: ahead + (Math.abs(x * dy) + Math.abs(y * dx)) * 2 };
    })
    .filter(({ ahead }) => ahead > 0)
    .sort((a, b) => a.score - b.score);
  return nearest?.n;
}

/**
 * Put the focus on a box, and read it out.
 *
 * Parameters
 * ----------
 * id : string
 *     The box's id.
 */
function focusBox(id) {
  S.focus = id;
  world.querySelectorAll('.n').forEach(el => el.setAttribute('tabindex', el.dataset.id === id ? 0 : -1));
  const el = world.querySelector(`.n[data-id="${CSS.escape(id)}"]`);
  el.focus();
  announce(el.getAttribute('aria-label'));
}

/** Listen for keys on the map. */
export function initMapKeys() {
  svg.addEventListener('keydown', onMapKey);
}
