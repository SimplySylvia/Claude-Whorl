import { $, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { G } from '../data/index.js';
import { ensureLayout, viewKey } from '../layout/index.js';
import { busy, fit, fitView, putFitView, tween } from '../map/camera.js';
import { render } from '../map/render.js';
import { inspectorWidth } from './inspector.js';
import { placeSelectionBar } from './selection-bar.js';
import { drawTabs } from './tabs.js';

export const app = $('app');

const probe = document.createElement('div');

export const safeArea = () => ({ b: probe.offsetHeight || 0, t: probe.offsetWidth || 0 });

export function sheetHeight(s) {
  const H = app.clientHeight,
    sa = safeArea();
  return s === 'full' ? H - sa.t - 66 : s === 'half' ? Math.round(H * 0.52) : 100 + sa.b;
}

export function insets() {
  const sa = safeArea(),
    cn = $('cnote'),
    top = cn.offsetTop + cn.offsetHeight + 12;
  if (S.mobile) {
    const sh = Math.min(S.snap === 'peek' ? sheetHeight('peek') : sheetHeight('half'), app.clientHeight * 0.55),
      o = { l: 8, r: 8, t: Math.max(sa.t + 70, top), b: sh + (S.snap === 'peek' ? 70 : 14) };
    /* on a phone the header, tabs and toolbar sit on solid bands, so the map never peeks around them */
    app.style.setProperty('--tb', o.t - 6 + 'px');
    app.style.setProperty('--bb', o.b - 4 + 'px');
    return o;
  }
  if (S.bare) return { l: 10, r: 10, t: 10, b: 10 };
  return {
    l: S.lp ? 292 : 12,
    r: S.rp ? S.rpw + 12 : 12,
    t: Math.max(70, top),
    b: S.cons
      ? Math.min(320, app.clientHeight * 0.4) + 80
      : Math.max(
          70,
          (() => {
            const m = $('mini');
            return m && !m.hidden && !S.bare ? m.offsetHeight + 84 : 0;
          })(),
        ),
  };
}

/* v4.26: side panels slide and fade in and out (Web Animations, so it works in every browser); the panel keeps its width while it leaves */
function slidePanel(el, show, dir) {
  const was = !el.hidden && !el._closing;
  if (show === was) return;
  el.getAnimations().forEach(a => a.cancel());
  el._closing = false;
  if (reducedMotion || S.mobile || S.bare) {
    el.hidden = !show;
    return;
  }
  const off = { opacity: 0, transform: `translateX(${dir * 22}px) scale(.985)` },
    on = { opacity: 1, transform: 'none' };
  if (show) {
    el.hidden = false;
    el.animate([off, on], { duration: 280, easing: 'cubic-bezier(.05,.7,.1,1)' });
  } else {
    el._closing = true;
    const a = el.animate([on, off], { duration: 200, easing: 'cubic-bezier(.3,0,.8,.15)', fill: 'forwards' });
    a.onfinish = () => {
      if (el._closing) {
        el.hidden = true;
        el._closing = false;
      }
      a.cancel();
    };
  }
}

export function layout(refit) {
  if (layout.vk !== viewKey()) {
    const first = !layout.vk;
    layout.vk = viewKey();
    if (!first) {
      Object.keys(G).forEach(ensureLayout);
      render();
    }
  }
  const was = S.mobile;
  S.mobile = app.clientWidth <= 760;
  app.classList.toggle('m', S.mobile);
  if (S.mobile !== was || !layout.done) {
    layout.done = true;
    if (S.mobile) {
      $('pLayers').appendChild($('layersBox'));
      $('pCons').appendChild($('drawer'));
    } else {
      $('lpanel').appendChild($('layersBox'));
      app.insertBefore($('drawer'), $('nav'));
      if (S.itab === 'layers' || S.itab === 'cons') S.itab = 'find';
    }
  }
  app.style.setProperty('--lw', !S.mobile && S.lp && !S.bare ? '280px' : '0px');
  S.rpw = inspectorWidth();
  $('rsz')?.setAttribute('aria-valuenow', S.rpw);
  app.classList.toggle('rpfull', !!(S.rpFull && S.rp && !S.mobile && !S.bare));
  app.style.setProperty('--rw', !S.mobile && S.rp && !S.bare ? S.rpw + 'px' : '0px');
  app.classList.toggle('bare', S.bare);
  app.style.setProperty('--rwo', S.rpw + 'px');
  slidePanel($('lpanel'), !(S.mobile || !S.lp), -1);
  slidePanel($('side'), !(!S.mobile && !S.rp), 1);
  $('drawer').classList.toggle('closed', !S.mobile && !S.cons);
  if (S.mobile) {
    const h = sheetHeight(S.snap);
    $('side').style.height = h + 'px';
    app.style.setProperty('--sh', h + 'px');
    app.style.setProperty('--cb', '0px');
  } else {
    $('side').style.height = '';
    app.style.setProperty('--cb', S.cons ? '330px' : '0px');
  }
  ['peek', 'half', 'full'].forEach(s => app.classList.toggle('snap-' + s, S.mobile && S.snap === s));
  $('bInsp').setAttribute('aria-pressed', S.rp);
  $('bLayers').setAttribute('aria-pressed', S.lp);
  $('bCons').setAttribute('aria-pressed', S.cons);
  $('tSel').setAttribute('aria-pressed', S.tool === 'select');
  $('tHand').setAttribute('aria-pressed', S.tool === 'hand');
  $('board').dataset.tool = S.tool;
  $('bWheel').setAttribute('aria-checked', S.wheelZoom);
  const ph = document.body.classList.contains('phone');
  $('bPhone').textContent = ph ? 'Exit phone preview' : 'Phone preview';
  $('bPhone').hidden = !ph && innerWidth <= 760;
  $('pcap').hidden = !ph;
  drawTabs();
  const tb = $('tbar');
  tb.style.left = '';
  tb.classList.remove('tight');
  if (!S.mobile && !S.bare) {
    const a = app.getBoundingClientRect(),
      t = tb.getBoundingClientRect(),
      nr = (parseFloat(app.style.getPropertyValue('--lw')) || 0) + 12 + $('nav').querySelector('.bar').offsetWidth,
      room = a.width - (parseFloat(app.style.getPropertyValue('--rw')) || 0) - nr - 20;
    // Beside a wide inspector the tools keep their icons and drop their words.
    tb.classList.toggle('tight', t.width > room);
    /* from layout values, not the rect: the HUD may still be gliding */ if (t.left - a.left < nr + 8)
      tb.style.left = nr + 8 + tb.offsetWidth / 2 + 'px';
  }
  if (refit && !busy) {
    putFitView(fit());
    tween(fitView, 220);
  }
  placeSelectionBar();
}

export function initFrame() {
  /* ================= APP SHELL: panels, sheet, menus, palette ================= */
  Object.assign(S, {
    lp: innerWidth >= 1280,
    rp: true,
    cons: false,
    itab: 'find',
    snap: 'peek',
    drill: true,
    tool: 'select',
    wheelZoom: false,
    mobile: false,
    bare: false,
    space: false,
  });
  S.wheelZoom = true;
  try {
    S.wheelZoom = localStorage.getItem('whorl-wheel') !== '0';
  } catch (e) {}
  probe.style.cssText = 'position:absolute;visibility:hidden;height:var(--sab);width:var(--sat)';
  app.appendChild(probe);
}
