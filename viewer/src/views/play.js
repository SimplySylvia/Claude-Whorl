import { $, esc, reducedMotion } from '../core/dom.js';
import { formatMs } from '../core/format.js';
import { announce, toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { G, PLAY, PLAYFOR } from '../data/index.js';
import { along, centre } from '../layout/geometry.js';
import { focusOn, tween, view } from '../map/camera.js';
import { drawEffects } from '../map/effects.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { defaultTrail, graphOf } from '../model/graph.js';
import { app, insets, layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';

/* ---------- play-through ---------- */
export const playStep = () => S.play && PLAY[S.play.k].steps[S.play.i];

let playTimer = null;

let tokenFrame = null;

export function playOpen(k) {
  closeMenus();
  k = k || PLAYFOR(S.cur);
  if (!PLAY[k]) return toast('This map has nothing to play through yet.');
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

export function playGo(i) {
  const sc = PLAY[S.play.k];
  i = Math.max(0, Math.min(sc.steps.length - 1, i));
  S.play.i = i;
  const st = sc.steps[i];
  const anim = () => {
    const gr = graphOf(S.cur),
      to = gr.nodes.find(n => n.id === st.n),
      fr = st.from && gr.nodes.find(n => n.id === st.from);
    cancelAnimationFrame(tokenFrame);
    if (!to) {
      S.tok = null;
      drawEffects();
      return;
    }
    const b = centre(to);
    if (!fr || reducedMotion) {
      S.tok = { ...b, err: st.err };
      drawEffects();
      return;
    }
    const a = centre(fr),
      t0 = performance.now(),
      ms = 520 / S.play.speed;
    const ed = gr.edges.find(x => x.f === st.from && x.t === st.n),
      rp = ed && ed._pts ? ed._pts : [a, b];
    const f = t => {
      if (!S.play) return;
      const u = Math.min(1, (t - t0) / ms),
        e = u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2,
        q = along(rp, e);
      S.tok = { x: q.x, y: q.y, err: st.err && u >= 1 };
      drawEffects();
      if (u < 1) tokenFrame = requestAnimationFrame(f);
    };
    tokenFrame = requestAnimationFrame(f);
  };
  if (S.cur !== st.g) {
    S.tok = null;
    setGraph(st.g, { trail: defaultTrail(st.g) });
    setTimeout(anim, reducedMotion ? 0 : 380);
  } else {
    render();
    refresh();
    anim();
  }
  /* keep the step in view */
  const n = graphOf(st.g).nodes.find(m => m.id === st.n);
  if (n && S.cur === st.g) {
    const p = centre(n),
      sx = view.x + p.x * view.k,
      sy = view.y + p.y * view.k,
      ins = insets();
    if (sx < ins.l || sx > app.clientWidth - ins.r || sy < ins.t || sy > app.clientHeight - ins.b)
      tween(focusOn(n, view.k), 260);
  }
  drawPlayer();
  announce(`Step ${i + 1} of ${sc.steps.length}. ${st.txt}`);
  clearTimeout(playTimer);
  if (S.play.on) {
    if (i < sc.steps.length - 1) playTimer = setTimeout(() => playGo(S.play.i + 1), 1700 / S.play.speed);
    else {
      S.play.on = false;
      drawPlayer();
    }
  }
}

export function playToggle() {
  if (!S.play) return;
  S.play.on = !S.play.on;
  const n = PLAY[S.play.k].steps.length;
  if (S.play.on && S.play.i >= n - 1) playGo(0);
  else if (S.play.on) playTimer = setTimeout(() => playGo(S.play.i + 1), 500 / S.play.speed);
  else clearTimeout(playTimer);
  drawPlayer();
}

function machineState() {
  const sc = PLAY[S.play.k];
  let s = null;
  for (let j = 0; j <= S.play.i; j++) if (sc.steps[j].st) s = sc.steps[j].st;
  return s;
}

function drawPlayer() {
  if (!S.play) return;
  const sc = PLAY[S.play.k],
    st = sc.steps[S.play.i] || sc.steps[0],
    n = sc.steps.length,
    tot = sc.steps[n - 1].t || 1,
    ss = machineState();
  $('pSel').value = S.play.k;
  $('pStep').textContent = `${S.play.i + 1} / ${n}`;
  $('pTime').textContent = `${formatMs(st.t)} / ${formatMs(tot)}`;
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

export function initPlayer() {
  (function () {
    const d = document.createElement('div');
    d.className = 'player hud';
    d.id = 'player';
    d.hidden = true;
    d.setAttribute('role', 'region');
    d.setAttribute('aria-label', 'Play through');
    d.innerHTML = `<div class="pcap"><span class="pstep" id="pStep"></span><span class="ptxt" id="pTxt" aria-live="off"></span><span id="pSm"></span></div>
 <div class="prow"><select id="pSel" aria-label="Scenario">${Object.entries(PLAY)
   .map(([k, v]) => `<option value="${k}">${esc(v.title)}</option>`)
   .join('')}</select>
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
