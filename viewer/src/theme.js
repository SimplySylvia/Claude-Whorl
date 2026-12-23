import { $ } from './env.js';

/** Dark by default, with a choice of light or whatever the system uses. The choice is kept in this browser. */
const system = matchMedia('(prefers-color-scheme: light)');
let choice = 'dark';

export function setTheme(to = choice) {
  choice = to;
  document.documentElement.dataset.theme = to === 'system' ? (system.matches ? 'light' : 'dark') : to;
  document.querySelector('meta[name=theme-color]').content = getComputedStyle(document.documentElement)
    .getPropertyValue('--surface-0')
    .trim();
  document.querySelectorAll('[data-theme-set]').forEach(b => b.setAttribute('aria-checked', b.dataset.themeSet === to));
}

export function init() {
  try {
    choice = localStorage.getItem('whorl-theme') || choice;
  } catch {}
  setTheme();
  system.addEventListener('change', () => setTheme());
  $('appm').addEventListener('click', e => {
    const to = e.target.closest('[data-theme-set]')?.dataset.themeSet;
    if (!to) return;
    setTheme(to);
    try {
      localStorage.setItem('whorl-theme', to);
    } catch {}
  });
}
