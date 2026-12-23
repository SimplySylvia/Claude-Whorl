/** Telling the person something: out loud, in a passing message, in a dialog, or by filling the clipboard. */

import { $, esc } from './dom.js';

/**
 * Say something to a screen reader, with nothing shown.
 *
 * Parameters
 * ----------
 * t : string
 *     What to say.
 */
export function announce(t) {
  $('live').textContent = t;
}

/**
 * Show a short message for 2.6 seconds.
 *
 * Parameters
 * ----------
 * t : string
 *     The message. A new one replaces the last.
 */
export function toast(t) {
  const e = $('toast');
  e.textContent = t;
  e.classList.add('on');
  clearTimeout(toast.t);
  toast.t = setTimeout(() => e.classList.remove('on'), 2600);
}

/**
 * Open the page's dialog, with the focus on its close button.
 *
 * Parameters
 * ----------
 * title : string
 *     Its heading.
 * html : string
 *     Its body, as HTML.
 */
export function dialog(title, html) {
  $('dlgt').textContent = title;
  $('dlgb').innerHTML = html;
  $('dlg').classList.add('on');
  $('dlgx').focus();
}

/**
 * Put text on the clipboard and say so. A promise, settled once that is done.
 *
 * Parameters
 * ----------
 * text : string
 *     The text.
 * what : string
 *     What it is, to follow the word "Copied".
 *
 * Notes
 * -----
 * When the browser refuses, a dialog shows the text to copy by hand.
 */
export async function copy(text, what) {
  try {
    await navigator.clipboard.writeText(text);
    toast(`Copied ${what}.`);
  } catch (e) {
    dialog(
      `Copy ${what}`,
      `<p class="note">Your browser blocked the clipboard. Select all and copy:</p><textarea readonly>${esc(text)}</textarea>`,
    );
  }
}

/** Let the dialog close by its button and by a click outside it. */
export function initDialog() {
  $('dlgx').onclick = () => $('dlg').classList.remove('on');
  $('dlg').addEventListener('click', e => {
    if (e.target.id === 'dlg') $('dlg').classList.remove('on');
  });
}
