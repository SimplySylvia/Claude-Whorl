import { $, esc } from './dom.js';

export function announce(t) {
  $('live').textContent = t;
}

/* ================= ACTIONS ================= */
export function toast(t) {
  const e = $('toast');
  e.textContent = t;
  e.classList.add('on');
  clearTimeout(toast.t);
  toast.t = setTimeout(() => e.classList.remove('on'), 2600);
}

export function dialog(title, html) {
  $('dlgt').textContent = title;
  $('dlgb').innerHTML = html;
  $('dlg').classList.add('on');
  $('dlgx').focus();
}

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

export function initDialog() {
  $('dlgx').onclick = () => $('dlg').classList.remove('on');
  $('dlg').addEventListener('click', e => {
    if (e.target.id === 'dlg') $('dlg').classList.remove('on');
  });
}
