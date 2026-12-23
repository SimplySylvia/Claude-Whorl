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
import { setView } from '../panels/outline.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';
import { closePalette, openPalette } from '../shell/palette.js';
import { showShortcuts } from '../shell/shortcuts.js';
import { drawTabs, openConsole } from '../shell/tabs.js';
import { tour } from '../shell/tour.js';
import { viewCentre, zoomTo, zoomToSelection } from '../shell/zoom.js';
import { MODES, setMode } from '../views/modes.js';
import { playClose, playGo, playOpen, playToggle } from '../views/play.js';

const inside = (e, selector) => !!e.target.closest?.(selector);

const toggleInterface = () => {
  S.bare = !S.bare;
  layout(true);
};
const setTool = tool => {
  S.tool = tool;
  layout();
};
const press = id => $(id).click();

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
    if (S.mobile) return setView('out');
    S.lp = !S.lp;
    layout(true);
  },
  i: () => {
    S.rp = !S.rp;
    layout(true);
  },
  m: () => press('bMiniT'),
  f: () => press('bOnly'),
  t: () => press('bHeat'),
  v: () => setTool('select'),
  h: () => setTool('hand'),
  p: () => (S.play ? playToggle() : playOpen()),
  ...Object.fromEntries(MODES.map(([mode, , key]) => [key, () => setMode(mode)])),
};

const PLAY_KEYS = {
  ' ': () => playToggle(),
  Home: () => playGo(0),
  End: () => playGo(1e9),
};

function onKey(e) {
  if (['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'Escape') return onEscape(e);
  if (inside(e, '.menu') || onChord(e) || e.ctrlKey || e.metaKey || e.altKey) return;
  if (S.play && onPlayKey(e)) return;
  if (e.key === ' ' && !inside(e, '.n,button,a,summary,[role=treeitem]')) return holdHand(e);
  if (e.key === 'Enter' && S.selNode && !inside(e, 'button,.n,[role=treeitem],summary')) return enter(S.selNode);
  KEYS[e.key.toLowerCase()]?.();
}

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

function goUp() {
  up();
  setTimeout(focusFirstBox, reducedMotion ? 0 : 600);
}

const focusFirstBox = () => world.querySelector('.n[tabindex="0"]')?.focus();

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

function onPlayKey(e) {
  if (inside(e, 'button,select,a,summary,input')) return false;
  if (e.key === ' ') e.preventDefault();
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  if (step && !inside(e, '.n')) playGo(S.play.i + step);
  else if (PLAY_KEYS[e.key]) PLAY_KEYS[e.key]();
  else return false;
  return true;
}

function holdHand(e) {
  e.preventDefault();
  S.space = true;
  $('board').classList.add('space');
}

function stepFinding(by) {
  const list = shownFindings();
  if (!list.length) return;
  const at = list.findIndex(f => f.id === S.sel);
  pickFinding(list[(at + by + list.length) % list.length].id);
}

export function initKeyboard() {
  document.addEventListener('keydown', onKey);
  document.addEventListener('keyup', e => {
    if (e.key !== ' ' || !S.space) return;
    S.space = false;
    $('board').classList.remove('space');
  });
}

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

function focusBox(id) {
  S.focus = id;
  world.querySelectorAll('.n').forEach(el => el.setAttribute('tabindex', el.dataset.id === id ? 0 : -1));
  const el = world.querySelector(`.n[data-id="${CSS.escape(id)}"]`);
  el.focus();
  announce(el.getAttribute('aria-label'));
}

export function initMapKeys() {
  svg.addEventListener('keydown', onMapKey);
}
