

// No imports here: files that need these while they load must find them ready.
export const $ = id => document.getElementById(id);

export const esc = s =>
  String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

/* v4.24: shortcut labels follow the OS (⌘ on Apple, Ctrl elsewhere); touch-only devices hide keycaps */
const IS_MAC = /mac|iphone|ipad|ipod/i.test(
  (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent,
);

export const MODK = IS_MAC ? '⌘' : 'Ctrl ';

export const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

export function initShortcutLabels() {
  document.querySelectorAll('kbd[data-mod]').forEach(k => {
    k.textContent = MODK + k.dataset.mod;
  });
  document.documentElement.classList.toggle('mac', IS_MAC);
}
