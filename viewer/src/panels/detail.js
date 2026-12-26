/** The details below the list: of a finding, of a box, or of the picture. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, MARKS, RULES, SAMPLE } from '../data/index.js';
import { logoTag } from '../map/icons.js';
import { severityIcon, severityNote } from '../map/severity.js';
import {
  SEVERITY_NAMES,
  boxesIn,
  findingsAt,
  findingsBeneath,
  isOpen,
  severityOf,
  status,
  visible,
  worstUnder,
} from '../model/findings.js';
import { graphOf, graphsUnder, kids, layerName, openings, parentsOf } from '../model/graph.js';
import { saidOf } from '../model/names.js';
import { LANGUAGES, LANGUAGE_LOGOS, logoFor, techOf } from '../model/tech.js';
import { boxFacts } from './box-detail.js';
import { runtimeEvidence } from './runtime.js';
import { findingExcerpts } from './source.js';

/**
 * Write a link to a box that an explanation cites.
 *
 * Parameters
 * ----------
 * c : Array<string>
 *     The picture's id and the box's.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function citeButton(c) {
  const gr = G[c[0]],
    n = gr.nodes.find(m => m.id === c[1]);
  return `<button class="cite" data-go="${esc(c[0])}:${esc(c[1])}" title="${esc(c[0])}#${esc(c[1])}">${esc(n ? n.label : c[1])}</button>`;
}

/**
 * Write a sentence of Claude's, with what it quotes from the code set as code.
 *
 * Parameters
 * ----------
 * text : string
 *     The sentence. A quote is between backticks.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
const withCode = text => esc(text).replace(/`([^`]+)`/g, '<code>$1</code>');

/** Draw the details of what is chosen: a finding, else a box, else the picture. */
export function drawDetail() {
  const f = F.find(x => x.id === S.sel),
    n = S.selNode && graphOf(S.cur).nodes.find(m => m.id === S.selNode);
  $('detail').innerHTML = f && visible(f) && S.drill ? findingDetail(f) : n ? boxDetail(n) : pictureSummary();
}

/**
 * Write everything about a finding. What a script found and what Claude says about it stay apart.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function findingDetail(f) {
  return [
    findingHead(f),
    layerTrail(f),
    dismissal(f),
    factCard(f),
    runtimeEvidence(f),
    f.claude ? claudeCard(f.claude) : '',
    actionButtons(f),
    S.dis === f.id ? DISMISS_FORM : '',
    S.ask === f.id ? askClaude(f.qa || []) : '',
  ].join('');
}

/**
 * Write a finding's title, labels and severity.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function findingHead(f) {
  const sv = severityOf(f),
    st = status(f);
  return (
    `<button class="back" data-act="back">‹ All findings</button><div class="dh">${severityIcon(sv.s)}<div style="flex:1"><h2>${esc(f.title)}</h2><p class="meta">${f.rule} · ${esc(f.file)} · id ${f.id}</p></div></div>` +
    `<p style="display:flex;flex-wrap:wrap;gap:5px">${S.diff && f.isNew && st === 'open' ? '<span class="pill new">new on this branch</span>' : ''}${st !== 'open' ? `<span class="pill ${st === 'fixed' ? 'fixed' : 'base'}">${st}</span>` : ''}${f.beta ? '<span class="pill base">beta lens</span>' : ''}<span class="pill base" title="${esc(sv.expl)}">${SEVERITY_NAMES[sv.s]}${sv.unc ? ' (unconfirmed)' : ''}</span></p>` +
    `<p class="note">Severity: ${esc(sv.expl)}.</p>`
  );
}

/**
 * Write the way down to a finding, a button for each layer.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function layerTrail(f) {
  return `<div class="stack" aria-label="This loop at each layer">${f.stack.map(([gid, ns], i) => `${i ? '<span aria-hidden="true">›</span>' : ''}<button data-stack="${gid}" aria-current="${gid === S.cur}"><small>${layerName(G[gid])}</small>${esc(G[gid].title)}</button>`).join('')}</div>`;
}

/**
 * Say who dismissed a finding, and why.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for one that isn't dismissed.
 */
function dismissal(f) {
  if (status(f) !== 'dismissed' || !f.dismiss) return '';
  return `<div class="fact"><div class="lab"><b>Dismissed</b> · ${esc(f.dismiss.by)}</div>${esc(f.dismiss.reason)}: ${esc(f.dismiss.note)}</div>`;
}

/**
 * Write what the script found: the steps, where in the code, what the rule checked and why it might be wrong.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function factCard(f) {
  const R = RULES[f.rule];
  return `<div class="fact"><div class="lab"><b>Fact</b><span class="pill base">script · deterministic</span><span>whorl rules run · ${f.rule}</span></div>
   <p style="margin:4px 0;font-weight:600;font-size:14px">Why this fired</p><ol class="steps">${f.path.map((p, i) => `<li><button data-step="${i}" aria-pressed="${S.step === i}">${esc(p[2])}</button> <span class="meta">${esc(G[p[0]].title)}</span></li>`).join('')}</ol>
   ${S.ov && MARKS[f.id] ? `<p style="margin:8px 0 0;font-weight:600;font-size:14px">Where in the code</p>${findingExcerpts(f)}<p class="note" style="margin:4px 0 0">Numbers match the steps above. Wavy: cause. Dotted: consequence. Dashed box: what is not there. Click a mark to light its step.</p>` : ''}
   <p style="margin:8px 0 2px;font-weight:600;font-size:14px">Facts the rule matched</p><ul class="why">${f.why.map(w => `<li>${esc(w)}</li>`).join('')}</ul>
   <details><summary>Why it might be wrong</summary><ul class="why">${R.lim.map(w => `<li>${esc(w)}</li>`).join('')}</ul></details></div>`;
}

/**
 * Write Claude's explanation, marked as Claude's, with the boxes it cites.
 *
 * Parameters
 * ----------
 * c : Object
 *     The explanation.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function claudeCard(c) {
  return `<div class="claude"><div class="lab"><b>Claude</b><span>${esc(c.who)}</span><span class="pill ver-ok">verified: ${c.cites.length} citation${c.cites.length > 1 ? 's' : ''} resolve</span><span>may be wrong</span></div>${c.fp ? `<p><b>Likely false positive?</b> ${withCode(c.fp)}</p>` : ''}<p>${withCode(c.text)}</p><p class="note">Based on ${c.cites.map(citeButton).join(', ')}</p></div>`;
}

/**
 * Write the buttons that fit a finding's status.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function actionButtons(f) {
  const now = status(f);
  const button = (act, name, look = 'go2') => `<button class="${look}" data-act="${act}">${name}</button>`;
  return `<div class="acts">${[
    button('handoff', 'Copy for Quorum', 'go'),
    button('ask', 'Ask Claude'),
    now === 'open' || now === 'baselined' ? button('dismiss', 'Dismiss…') : '',
    now === 'dismissed' ? button('restore', 'Restore') : '',
    button('mer', 'Copy Mermaid'),
  ].join('')}</div>`;
}

/** The form that asks why. */
const DISMISS_FORM = `<form class="pop" id="disf"><p style="margin:0 0 4px;font-weight:600">Why dismiss it?</p>${['False positive', 'Intended', 'Test-only code', "Won't fix"].map((r, i) => `<label><input type="radio" name="dr" value="${r}" ${i === 0 ? 'checked' : ''}> ${r}</label>`).join('')}<label for="dn" class="note">Note (the Auditor reads it on later runs)</label><textarea id="dn" placeholder="e.g. handled by the gateway's 10 s timeout"></textarea><div class="acts"><button class="go" type="submit">Dismiss</button><button class="go2" type="button" data-act="discancel">Cancel</button></div></form>`;

/**
 * Write the questions a person can put to Claude about a finding.
 *
 * Parameters
 * ----------
 * qa : Array<Array>
 *     The sample's questions with their answers. An empty list gives three common questions.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function askClaude(qa) {
  const questions = `<div class="pop"><p style="margin:0 0 6px;font-weight:600">Ask Claude about this finding</p><div class="chips">${(qa.length ? qa.map(q => q[0]) : ['Is this finding real?', 'What calls this?', 'What breaks if I change it?']).map((q, i) => `<button class="chip" data-q="${i}" aria-pressed="${S.askA === i}">${esc(q)}</button>`).join('')}</div>`;
  return `${questions}${S.askA == null ? '' : answer(qa[S.askA])}<button class="go2" data-act="copyask">Copy prompt for Claude Code</button></div>`;
}

/**
 * Write the answer to a question.
 *
 * Parameters
 * ----------
 * a : Array|undefined
 *     The question, its answer and what it cites.
 *
 * Returns
 * -------
 * string
 *     HTML. With no answer, a note says where to ask.
 */
function answer(a) {
  return a
    ? `<div class="claude" style="margin:6px 0"><div class="lab"><b>Claude</b><span>main session · answers cite the graph</span></div><p>${esc(a[1])}</p><p class="note">Based on ${a[2].map(citeButton).join(', ')}</p></div>`
    : `<p class="note">In the plugin this goes to your Claude Code session. Copy the prompt below and paste it there.</p>`;
}

/**
 * Name the app that a part of the platform runs.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box on a platform's picture, with `runs`.
 *
 * Returns
 * -------
 * string
 *     The app's name.
 */
const appOf = n => G.system.nodes.find(app => app.id === n.runs).label;

/**
 * Write everything about a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function boxDetail(n) {
  const d = findingsAt(S.cur, n.id),
    r = kids(n).length ? findingsBeneath(n) : null,
    ps = parentsOf[kids(n)[0]] || [];
  return `<h2>${esc(n.label)}</h2><p class="meta">${esc(S.cur)}#${esc(n.id)}${n.sub ? ' · ' + esc(n.sub) : ''}${n.lines ? ' · lines ' + n.lines.join(', ') : ''}${n.mod ? ' · ' + esc(n.mod) : ''}</p>
   ${nameCard(saidOf(n))}<p>${d.length ? `In ${d.length} finding${d.length > 1 ? 's' : ''} at this layer: ` + d.map(x => `<button class="cite" data-f="${x.id}">${esc(x.title)}</button>`).join(', ') + '.' : 'No finding at this layer.'}${r ? ` Beneath it: ${r.high} high, ${r.med} medium.` : ''}</p>
   ${techCard(n)}${ps.length > 1 ? `<p class="note">Its flow is shared by ${ps.length} systems.</p>` : ''}${boxFacts(S.cur, n)}
   <div class="acts">${openings(n)
     .map(id => `<button class="go" data-enter="${esc(n.id)}" data-into="${esc(id)}">${severityNote(worstUnder(id))}${n.runs ? `Show ${esc(appOf(n))} on the System layer` : `Open ${esc(G[id].title)}`}</button>`)
     .join('')}<button class="go2" data-act="ctx">What Claude sees</button></div>`;
}

/**
 * Write what Claude calls a box and says it does, marked as Claude's.
 *
 * Parameters
 * ----------
 * said : Object|undefined
 *     From `saidOf`.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a box with no name of Claude's.
 */
function nameCard(said) {
  if (!said) return '';
  const old = said.old ? '<p class="note">The code changed since Claude wrote this.</p>' : '';
  return `<div class="claude"><div class="lab"><b>Claude</b><span>calls it</span><span>may be wrong</span></div><p><b>${withCode(said.name)}</b></p>${said.does ? `<p>${withCode(said.does)}</p>` : ''}${old}</div>`;
}

/**
 * Write links to what runs an app.
 *
 * Parameters
 * ----------
 * n : Object
 *     The app's box on the System picture.
 *
 * Returns
 * -------
 * string
 *     HTML: a link for each platform. Nothing when no file says where it runs.
 */
function homesOf(n) {
  const homes = Object.entries(G).filter(([, gr]) => gr.layer < 0).flatMap(([gid, gr]) => gr.nodes.filter(part => part.runs === n.id).slice(0, 1).map(part => [gid, gr, part]));
  if (!homes.length || S.cur !== 'system') return '';
  return `<p>Runs on: ${homes.map(([gid, gr, part]) => `<button class="cite" data-go="${esc(gid)}:${esc(part.id)}" title="${esc(gr.title)}">${esc(part.res.about || part.label)}</button>`).join(' ')}</p>`;
}

/**
 * Write what a service is built with.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a box that isn't a service.
 */
function techCard(n) {
  const t = techOf(S.cur, n);
  if (!t) return '';
  const L = LANGUAGES[t.l];
  return `<div class="techs"><h3>Tech stack</h3><p class="meta">${LANGUAGE_LOGOS[t.l] ? logoTag(LANGUAGE_LOGOS[t.l]) : `<span class="ldot" style="background:${L[1]}"></span>`}${esc(L[0])} · ${esc(t.rt)}</p>${homesOf(n)}<ul class="tlist">${t.s.map(x => `<li>${logoFor(x) ? logoTag(logoFor(x)) : '<span class="lgt none"></span>'}${esc(x)}</li>`).join('')}</ul><p class="note">${SAMPLE ? 'From the lockfiles and manifests the indexer reads (package.json, go.mod, pyproject.toml) and, for runtime and hosting, from Datadog service tags.' : 'From the settings files in the repo and the packages the code calls.'} <button class="linkb" data-itab="stack">Whole stack, across repos →</button></p></div>`;
}

/**
 * Say how many findings are on the picture and beneath it.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function pictureSummary() {
  const gr = graphOf(S.cur),
    here = F.filter(f => isOpen(f) && boxesIn(f, S.cur)),
    below = F.filter(f => isOpen(f) && !boxesIn(f, S.cur) && f.stack.some(s => graphsUnder(S.cur).has(s[0])));
  return `<h2>${esc(gr.title)}</h2><p>${here.length ? `${here.length} finding${here.length > 1 ? 's' : ''} at this layer.` : 'No findings at this layer.'} ${below.length ? `${below.length} more beneath it: open a box with a red or amber badge.` : ''}</p><p class="note">Pick a finding to light its loop at every layer, or click a box to inspect it. Double-click or keep scrolling to go down a layer; Esc goes up.</p>`;
}
