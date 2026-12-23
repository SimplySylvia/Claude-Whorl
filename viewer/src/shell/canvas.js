import { $ } from '../core/dom.js';
import { S } from '../core/state.js';
import { closeMenus, openMenu } from './menus.js';

function applyCanvas() {
  const bd = $('board');
  bd.dataset.bg = S.bg;
  bd.dataset.bgc = S.bgc;
  document.querySelectorAll('button[data-bg]').forEach(b => b.setAttribute('aria-checked', b.dataset.bg === S.bg));
  document.querySelectorAll('button[data-bgc]').forEach(b => b.setAttribute('aria-checked', b.dataset.bgc === S.bgc));
}

export function initCanvas() {
  /* canvas pattern and colour (v4.16), remembered on this device */
  S.bg = localStorage.getItem('whorl-bg') || 'dots';
  S.bgc = localStorage.getItem('whorl-bgc') || 'neutral';
  document.querySelectorAll('[data-bg]').forEach(
    b =>
      (b.onclick = () => {
        S.bg = b.dataset.bg;
        localStorage.setItem('whorl-bg', S.bg);
        applyCanvas();
      }),
  );
  document.querySelectorAll('[data-bgc]').forEach(
    b =>
      (b.onclick = () => {
        S.bgc = b.dataset.bgc;
        localStorage.setItem('whorl-bgc', S.bgc);
        applyCanvas();
      }),
  );
  applyCanvas();
}

export function initCanvasShortcut() {
  $('bCanvasM').onclick = () => {
    closeMenus();
    openMenu('cvmenu', false);
    setTimeout(() => {
      const c = document.querySelector('#cvmenu .cvs');
      c && c.scrollIntoView({ block: 'nearest' });
      c && c.classList.add('flash');
      setTimeout(() => c && c.classList.remove('flash'), 1200);
    }, 50);
  };
}
