/**
 * Small helpers for the page itself. It imports nothing: files that need these while they load must find them ready.
 */

/**
 * Get an element by its id.
 *
 * Parameters
 * ----------
 * id : string
 *     The id.
 *
 * Returns
 * -------
 * HTMLElement|null
 *     The element.
 */
export const $ = id => document.getElementById(id);

/** The page's outermost element. */
export const app = $('app');

/**
 * Make text safe to put into HTML, in an element or an attribute.
 *
 * Parameters
 * ----------
 * s : *
 *     The text. Anything else is turned into text first.
 *
 * Returns
 * -------
 * string
 *     The text with `& < > " '` escaped.
 */
export const esc = s =>
  String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

/** Whether this is an Apple device, where shortcuts use ⌘. */
const IS_MAC = /mac|iphone|ipad|ipod/i.test(
  (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent,
);

/** The name of the shortcut key on this system: ⌘, or Ctrl and a space. */
export const MODK = IS_MAC ? '⌘' : 'Ctrl ';

/** Whether the person asked their system for less motion. Nothing on the page animates then. */
export const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Write this system's shortcut key into every key cap that needs one. */
export function initShortcutLabels() {
  document.querySelectorAll('kbd[data-mod]').forEach(k => {
    k.textContent = MODK + k.dataset.mod;
  });
  document.documentElement.classList.toggle('mac', IS_MAC);
}
