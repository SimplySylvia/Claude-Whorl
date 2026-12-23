import { $ } from '../core/dom.js';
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
import { app, layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus, openSystemMenu } from '../shell/menus.js';
import { openMachine, setMode } from '../views/modes.js';
import { playOpen } from '../views/play.js';

export function initClicks() {
  document.addEventListener('click', e => {
    const t = e.target.closest(
      '[data-trail],[data-f],[data-go],[data-enter],[data-stack],[data-step],[data-act],[data-tab],[data-fk],[data-inview],[data-group],[data-q],[data-dt],[data-mini],[data-sib],[data-from],[data-copy],[data-key]',
    );
    if (!t) return;
    const d = t.dataset;
    if (d.trail !== undefined) {
      const i = +d.trail;
      if (i >= 0 && i < S.trail.length - 1) {
        const tr = S.trail.slice(0, i + 1),
          id = tr[i];
        setGraph(id, { trail: tr, keepFrom: true });
      }
    } else if (d.f) pickFinding(d.f);
    else if (d.go) {
      const [gid, nid] = d.go.split(':');
      goToBox(gid, nid);
    } else if (d.enter) enter(d.enter);
    else if (d.stack) {
      const f = F.find(x => x.id === S.sel),
        w = boxesIn(f, d.stack);
      setGraph(d.stack, { node: w ? [...w][0] : null });
    } else if (d.step !== undefined) {
      const f = F.find(x => x.id === S.sel),
        p = f.path[+d.step];
      S.step = +d.step;
      if (S.cur !== p[0]) setGraph(p[0]);
      else {
        render();
        refresh();
      }
      const el = world.querySelector(`.n[data-id="${CSS.escape(p[1])}"]`);
      if (el) {
        el.classList.add('pulse');
        setTimeout(() => el.classList.remove('pulse'), 3200);
      }
    } else if (d.tab) {
      S.tab = d.tab;
      drawFindings();
    } else if (d.fk) {
      S.fs[d.fk] = S.fs[d.fk] === d.fv ? null : d.fv;
      drawFindings();
    } else if (d.inview !== undefined) {
      S.fs.inview = !S.fs.inview;
      drawFindings();
    } else if (d.group !== undefined) {
      S.group = S.group === 'rule' ? 'place' : 'rule';
      drawFindings();
    } else if (d.q !== undefined) {
      S.askA = +d.q;
      drawDetail();
    } else if (d.dt) {
      if (d.dt === 'toggle') {
        S.cons = false;
        layout(true);
      } else {
        S.dtab = d.dt;
        drawConsole();
      }
    } else if (d.mini) {
      if (S.cur !== 'system') setGraph('system', { node: d.mini });
      else {
        S.selNode = d.mini;
        render();
        refresh();
      }
    } else if (d.sib) {
      setGraph(d.sib, { trail: [...S.trail.slice(0, -1), d.sib], keepFrom: true });
    } else if (d.from) {
      const [gg, nn] = d.from.split('|');
      S.from = { g: gg, n: nn };
      S.trail = [...defaultTrail(gg), S.cur];
      render();
      refresh();
    } else if (d.key && t.getAttribute('role') === 'treeitem') {
      putTreeFocus(d.key);
      const r = treeRows.find(r => r.it.key === d.key);
      if (r && r.has && e.target.closest('.tw')) {
        r.exp ? EXPANDED.delete(d.key) : EXPANDED.add(d.key);
        drawOutline();
      } else if (r) {
        drawOutline();
        if (e.detail >= 2) showItem(r.it);
      }
    } else if (d.act) runAction(d.act);
  });
}

export function initViewClicks() {
  /* ---------- events ---------- */
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-mode],[data-sm],[data-play],[data-sys],[data-copy="ddq"]');
    if (!t) return;
    const d = t.dataset;
    if (d.mode) setMode(d.mode);
    else if (d.sm) {
      if (d.sm === 'index') {
        setMode('states');
      } else {
        const [m, st] = d.sm.split('|');
        openMachine(m, st);
      }
    } else if (d.play) playOpen(d.play);
    else if (d.sys !== undefined) {
      if (!$('ctx').hidden && $('ctx').dataset.sys) {
        closeMenus();
        $('ctx').dataset.sys = '';
        return;
      }
      const cr = $('crumbs').getBoundingClientRect(),
        a = app.getBoundingClientRect();
      openSystemMenu(Math.max(12, cr.left - a.left - 8), cr.bottom - a.top + 14);
      $('ctx').dataset.sys = '1';
    } else if (d.copy === 'ddq')
      copy('service:shopfront-payments resource_name:"POST /checkout" @duration:>3s env:prod', 'the Datadog query');
  });
}
