/** Dark by default, with a choice of light or whatever the system uses. The choice is kept in this browser. */

import { $ } from './dom.js';

/** The system's own preference, watched for changes. */
const system = matchMedia('(prefers-color-scheme: light)');

/** What the person chose: `dark`, `light` or `system`. */
let choice = 'dark';

/**
 * Switch the page's colours, the browser's bar and the ticks in the menu.
 *
 * Parameters
 * ----------
 * to : string, optional
 *     `dark`, `light` or `system`. By default, the choice as it stands.
 */
function setTheme(to = choice) {
  choice = to;
  document.documentElement.dataset.theme = to === 'system' ? (system.matches ? 'light' : 'dark') : to;
  document.querySelector('meta[name=theme-color]').content = getComputedStyle(document.documentElement)
    .getPropertyValue('--surface-0')
    .trim();
  document.querySelectorAll('[data-theme-set]').forEach(b => b.setAttribute('aria-checked', b.dataset.themeSet === to));
}

/** Apply the saved choice, and listen to the menu and to the system. */
export function initTheme() {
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
