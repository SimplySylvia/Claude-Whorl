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

export function initKeyboard() {
  /* global keys */
  document.addEventListener('keydown', e => {
    const tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return;
    if (e.key === 'Escape') {
      if ($('dlg').classList.contains('on')) {
        $('dlg').classList.remove('on');
        return;
      }
      if (!$('pal').hidden) {
        closePalette();
        return;
      }
      if (S.rpFull) {
        S.rpFull = false;
        layout(false);
        drawTabs();
        return;
      }
      if (!$('ctx').hidden || !$('appm').hidden || !$('zmenu').hidden || !$('cvmenu').hidden) {
        closeMenus();
        return;
      }
      if (!$('tour').hidden) {
        tour(99);
        return;
      }
      if (S.play) {
        playClose();
        return;
      }
      if (S.bare) {
        S.bare = false;
        layout(true);
        return;
      }
      if (e.target.closest && e.target.closest('.panel') && !e.target.closest('#board')) return;
      e.preventDefault();
      if (S.selNode) {
        S.selNode = null;
        render();
        refresh();
        return;
      }
      up();
      setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reducedMotion ? 0 : 600);
      return;
    }
    if (e.target.closest && e.target.closest('.menu')) return;
    const mod = e.ctrlKey || e.metaKey;
    if (e.key === '/' || (e.key === 'k' && mod)) {
      e.preventDefault();
      $('pal').hidden ? openPalette() : closePalette();
      return;
    }
    if (mod && e.key === '\\') {
      e.preventDefault();
      S.bare = !S.bare;
      layout(true);
      return;
    }
    if (mod && (e.key === '=' || e.key === '+' || e.key === '-')) {
      e.preventDefault();
      zoomAt(...viewCentre(), e.key === '-' ? 1 / 1.3 : 1.3);
      return;
    }
    if (e.shiftKey && !mod && (e.code === 'Digit1' || e.code === 'Digit2' || e.code === 'Digit0')) {
      e.preventDefault();
      e.code === 'Digit1'
        ? (putFitView(fit()), tween(fitView, 200))
        : e.code === 'Digit2'
          ? zoomToSelection()
          : zoomTo(1);
      return;
    }
    if (mod || e.altKey) return;
    if (S.play && !(e.target.closest && e.target.closest('button,select,a,summary,input'))) {
      if (e.key === ' ') {
        e.preventDefault();
        playToggle();
        return;
      }
      if (e.key === 'ArrowRight' && !e.target.closest('.n')) {
        playGo(S.play.i + 1);
        return;
      }
      if (e.key === 'ArrowLeft' && !e.target.closest('.n')) {
        playGo(S.play.i - 1);
        return;
      }
      if (e.key === 'Home') {
        playGo(0);
        return;
      }
      if (e.key === 'End') {
        playGo(1e9);
        return;
      }
    }
    if (e.key === ' ' && !(e.target.closest && e.target.closest('.n,button,a,summary,[role=treeitem]'))) {
      e.preventDefault();
      if (!S.space) {
        S.space = true;
        $('board').classList.add('space');
      }
      return;
    }
    const k = e.key.toLowerCase();
    if (e.key === '?') {
      showShortcuts();
      return;
    }
    if (k === 'o') {
      if (S.mobile) setView('out');
      else {
        S.lp = !S.lp;
        layout(true);
      }
      return;
    }
    if (k === 'i') {
      S.rp = !S.rp;
      layout(true);
      return;
    }
    if (e.key === '`') {
      if (S.mobile) openConsole();
      else {
        S.cons = !S.cons;
        layout(true);
        drawConsole();
      }
      return;
    }
    if (k === 'm') {
      $('bMiniT').click();
      return;
    }
    if (['1', '2', '3', '4'].includes(e.key)) {
      setMode(MODES[+e.key - 1][0]);
      return;
    }
    if (k === 'p') {
      S.play ? playToggle() : playOpen();
      return;
    }
    if (k === 'f') {
      $('bOnly').click();
      return;
    }
    if (k === 't') {
      $('bHeat').click();
      return;
    }
    if (k === 'v') {
      S.tool = 'select';
      layout();
      return;
    }
    if (k === 'h') {
      S.tool = 'hand';
      layout();
      return;
    }
    if (
      e.key === 'Enter' &&
      S.selNode &&
      !(e.target.closest && e.target.closest('button,.n,[role=treeitem],summary'))
    ) {
      enter(S.selNode);
      return;
    }
    if (e.key === ']' || e.key === '[') {
      const L = shownFindings();
      if (!L.length) return;
      let i = L.findIndex(f => f.id === S.sel);
      i = e.key === ']' ? (i + 1) % L.length : (i - 1 + L.length) % L.length;
      pickFinding(L[i].id);
      return;
    }
  });
  document.addEventListener('keyup', e => {
    if (e.key === ' ' && S.space) {
      S.space = false;
      $('board').classList.remove('space');
    }
  });
}

export function initMapKeys() {
  svg.addEventListener('keydown', e => {
    const el = e.target.closest('.n');
    const gr = graphOf(S.cur);
    if (e.key === 'Backspace') {
      e.preventDefault();
      up();
      setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reducedMotion ? 0 : 600);
      return;
    }
    if (e.key === '+' || e.key === '=') {
      zoomAt(svg.clientWidth / 2, svg.clientHeight / 2, 1.3);
      return;
    }
    if (e.key === '-') {
      zoomAt(svg.clientWidth / 2, svg.clientHeight / 2, 1 / 1.3);
      return;
    }
    if (!el) return;
    const n = gr.nodes.find(m => m.id === el.dataset.id);
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (kids(n).length) {
        enter(n.id);
        setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reducedMotion ? 0 : 700);
      } else {
        S.selNode = n.id;
        render();
        refresh();
        world.querySelector(`.n[data-id="${CSS.escape(n.id)}"]`)?.focus();
      }
      return;
    }
    const dir = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    if (!dir) return;
    e.preventDefault();
    const c = n,
      best = gr.nodes
        .filter(m => m !== c)
        .map(m => {
          const dx = m.x - c.x,
            dy = m.y - c.y,
            along = dx * dir[0] + dy * dir[1],
            off = Math.abs(dx * dir[1]) + Math.abs(dy * dir[0]);
          return { m, along, score: along + off * 2 };
        })
        .filter(o => o.along > 0)
        .sort((a, b) => a.score - b.score)[0];
    if (best) {
      S.focus = best.m.id;
      world.querySelectorAll('.n').forEach(x => x.setAttribute('tabindex', x.dataset.id === S.focus ? 0 : -1));
      const ne = world.querySelector(`.n[data-id="${CSS.escape(S.focus)}"]`);
      ne.focus();
      announce(ne.getAttribute('aria-label'));
    }
  });
}
