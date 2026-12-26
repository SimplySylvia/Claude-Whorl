/** The play-through: a request walked across the map, step by step, by hand or on its own. */

import { $, app, esc, reducedMotion } from '../core/dom.js';
import { formatMs } from '../core/format.js';
import { announce, toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { G, PLAY, PLAYFOR, PLAYOF, SAMPLE } from '../data/index.js';
import { along, centre } from '../layout/geometry.js';
import { easeInOut, focusOn, tween, view } from '../map/camera.js';
import { drawEffects } from '../map/effects.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { defaultTrail, graphOf } from '../model/graph.js';
import { FROM_CODE, walkCode } from '../model/walk-code.js';
import { insets, layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';

/**
 * Get the step the play-through is on.
 *
 * Returns
 * -------
 * Object|null|undefined
 *     The step. Nothing when none is playing.
 */
export const playStep = () => S.play && PLAY[S.play.k].steps[S.play.i];

/** Goes to the next step. */
let playTimer = null;

/** Moves the token. */
let tokenFrame = null;

/**
 * Open the player on a scenario.
 *
 * Parameters
 * ----------
 * k : string, optional
 *     The scenario. By default, the one that fits the current picture.
 */
export function playOpen(k) {
  closeMenus();
  k = k || choose();
  if (!PLAY[k]) return toast('Open a request or a job first, then play it.');
  $('pSel').innerHTML = Object.entries(PLAY)
    .map(([id, v]) => `<option value="${esc(id)}">${esc(v.title)}${id.startsWith(FROM_CODE) ? ' · from the code' : ''}</option>`)
    .join('');
  S.play = { k, i: -1, on: false, speed: 1 };
  S.selNode = null;
  app.classList.add('playing');
  $('player').hidden = false;
  if (S.mobile && S.snap !== 'peek') S.snap = 'peek';
  layout();
  drawPlayer();
  playGo(0);
  setTimeout(() => $('pPlay').focus({ preventScroll: true }), 0);
}

/**
 * Choose what to play on the picture that is open.
 *
 * Returns
 * -------
 * string|undefined
 *     The id of what was measured there, or else of the way through the code. On a function or a loop, that of the flow it was opened
 *     from. Elsewhere, the first that was measured.
 */
function choose() {
  if (SAMPLE) return PLAYFOR(S.cur);
  for (const gid of [S.cur, ...S.trail.toReversed()]) {
    const id = PLAYOF(gid) ?? FROM_CODE + gid;
    PLAY[id] ??= walkCode(G, gid) ?? undefined;
    if (PLAY[id]) return id;
    delete PLAY[id];
  }
  return PLAYFOR(S.cur);
}

/** Close the player and clear the map of it. */
export function playClose() {
  clearTimeout(playTimer);
  cancelAnimationFrame(tokenFrame);
  S.play = null;
  S.tok = null;
  app.classList.remove('playing');
  $('player').hidden = true;
  render();
  refresh();
  layout();
}

/**
 * Go to a step, on whichever picture it is.
 *
 * Parameters
 * ----------
 * i : number
 *     Its number, from 0. Beyond either end, the first or last.
 */
export function playGo(i) {
  const { steps } = PLAY[S.play.k];
  S.play.i = Math.max(0, Math.min(steps.length - 1, i));
  const step = steps[S.play.i];
  if (S.cur !== step.g) {
    S.tok = null;
    setGraph(step.g, { trail: defaultTrail(step.g) });
    setTimeout(() => moveToken(step), reducedMotion ? 0 : 380);
  } else {
    render();
    refresh();
    moveToken(step);
  }
  keepInView(step);
  drawPlayer();
  announce(`Step ${S.play.i + 1} of ${steps.length}. ${step.txt}`);
  scheduleNext(steps.length);
}

/**
 * Move the token along the wire to a step's box.
 *
 * Parameters
 * ----------
 * step : Object
 *     The step.
 */
function moveToken(step) {
  const gr = graphOf(S.cur),
    to = gr.nodes.find(n => n.id === step.n),
    from = step.from && gr.nodes.find(n => n.id === step.from);
  cancelAnimationFrame(tokenFrame);
  if (!to || !from || reducedMotion) {
    S.tok = to ? { ...centre(to), err: step.err } : null;
    return drawEffects();
  }
  const wire = gr.edges.find(e => e.f === step.from && e.t === step.n),
    path = wire?._pts ?? [centre(from), centre(to)],
    start = performance.now(),
    ms = 520 / S.play.speed;
  const frame = now => {
    if (!S.play) return;
    const t = Math.min(1, (now - start) / ms);
    S.tok = { ...along(path, easeInOut(t)), err: step.err && t >= 1 };
    drawEffects();
    if (t < 1) tokenFrame = requestAnimationFrame(frame);
  };
  tokenFrame = requestAnimationFrame(frame);
}

/**
 * Move the camera to a step's box when it is off screen or under a panel.
 *
 * Parameters
 * ----------
 * step : Object
 *     The step.
 */
function keepInView(step) {
  const n = S.cur === step.g && graphOf(step.g).nodes.find(m => m.id === step.n);
  if (!n) return;
  const x = view.x + centre(n).x * view.k,
    y = view.y + centre(n).y * view.k,
    { l, r, t, b } = insets();
  if (x < l || x > app.clientWidth - r || y < t || y > app.clientHeight - b) tween(focusOn(n, view.k), 260);
}

/**
 * Go on by itself after a moment, or stop at the end.
 *
 * Parameters
 * ----------
 * count : number
 *     How many steps there are.
 */
function scheduleNext(count) {
  clearTimeout(playTimer);
  if (!S.play.on) return;
  if (S.play.i < count - 1) {
    playTimer = setTimeout(() => playGo(S.play.i + 1), 1700 / S.play.speed);
    return;
  }
  S.play.on = false;
  drawPlayer();
}

/** Start or pause. From the last step, start again. */
export function playToggle() {
  if (!S.play) return;
  S.play.on = !S.play.on;
  const n = PLAY[S.play.k].steps.length;
  if (S.play.on && S.play.i >= n - 1) playGo(0);
  else if (S.play.on) playTimer = setTimeout(() => playGo(S.play.i + 1), 500 / S.play.speed);
  else clearTimeout(playTimer);
  drawPlayer();
}

/**
 * Find which state the play-through has reached.
 *
 * Returns
 * -------
 * string|null
 *     The state's name, or null before the first one.
 */
function machineState() {
  const sc = PLAY[S.play.k];
  let s = null;
  for (let j = 0; j <= S.play.i; j++) if (sc.steps[j].st) s = sc.steps[j].st;
  return s;
}

/** Update the player's buttons, text and track. */
function drawPlayer() {
  if (!S.play) return;
  const sc = PLAY[S.play.k],
    st = sc.steps[S.play.i] || sc.steps[0],
    n = sc.steps.length,
    tot = sc.steps[n - 1].t || 1,
    ss = machineState();
  $('pSel').value = S.play.k;
  $('pStep').textContent = `${S.play.i + 1} / ${n}`;
  $('pTime').textContent = st.t == null ? '' : `${formatMs(st.t)} / ${formatMs(tot)}`;
  $('pTxt').textContent = st.txt;
  $('pTxt').classList.toggle('err', !!st.err);
  $('pSm').innerHTML = ss
    ? `<button class="smb" data-sm="${sc.sm}|${ss}" title="Open the state machine">◆ ${esc(G[sc.sm].title)}: <b>${esc(ss)}</b></button>`
    : '';
  $('pSrc').textContent = sc.src;
  $('pPlay').innerHTML = S.play.on ? '❚❚' : '▶';
  $('pPlay').setAttribute('aria-label', S.play.on ? 'Pause' : 'Play');
  $('pRange').max = n - 1;
  $('pRange').value = S.play.i;
  $('pRange').setAttribute('aria-valuetext', `Step ${S.play.i + 1}: ${st.txt}`);
  $('pTicks').innerHTML = sc.steps
    .map(
      (s, j) =>
        `<span class="${s.err ? 'e' : s.slow ? 's' : ''}${j <= S.play.i ? ' done' : ''}" style="left:${(n > 1 ? j / (n - 1) : 0) * 100}%"></span>`,
    )
    .join('');
  $('pSpeed').textContent = S.play.speed + '×';
}

/** Add the player to the page and wire it up. */
export function initPlayer() {
  (function () {
    const d = document.createElement('div');
    d.className = 'player hud';
    d.id = 'player';
    d.hidden = true;
    d.setAttribute('role', 'region');
    d.setAttribute('aria-label', 'Play through');
    d.innerHTML = `<div class="pcap"><span class="pstep" id="pStep"></span><span class="ptxt" id="pTxt" aria-live="off"></span><span id="pSm"></span></div>
 <div class="prow"><select id="pSel" aria-label="Scenario"></select>
 <button class="hb sm" id="pFirst" aria-label="First step" title="First step (Home)">⏮</button><button class="hb sm" id="pPrev" aria-label="Previous step" title="Previous step (←)">‹</button><button class="hb pp" id="pPlay" aria-label="Play" title="Play or pause (Space)">▶</button><button class="hb sm" id="pNext" aria-label="Next step" title="Next step (→)">›</button><button class="hb sm" id="pLast" aria-label="Last step" title="Last step (End)">⏭</button>
 <div class="ptrack"><div class="pticks" id="pTicks" aria-hidden="true"></div><input type="range" id="pRange" min="0" max="1" step="1" value="0" aria-label="Step"></div>
 <span class="ptime" id="pTime"></span><button class="hb sm spd" id="pSpeed" aria-label="Speed" title="Speed">1×</button><button class="hb sm" id="pX" aria-label="Close player" title="Close (Esc)">×</button></div>
 <div class="psrc note" id="pSrc"></div>`;
    app.insertBefore(d, $('seltb'));
  })();
  $('pSel').onchange = e => {
    S.play.k = e.target.value;
    S.play.on = false;
    playGo(0);
  };
  $('pFirst').onclick = () => playGo(0);
  $('pPrev').onclick = () => playGo(S.play.i - 1);
  $('pNext').onclick = () => playGo(S.play.i + 1);
  $('pLast').onclick = () => playGo(1e9);
  $('pPlay').onclick = playToggle;
  $('pX').onclick = playClose;
  $('pRange').oninput = e => playGo(+e.target.value);
  $('pSpeed').onclick = () => {
    const v = [0.5, 1, 2, 4];
    S.play.speed = v[(v.indexOf(S.play.speed) + 1) % v.length];
    drawPlayer();
  };
}
