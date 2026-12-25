/** The Stack tab: what this part of the app is built with, and then the whole app across its repos. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { G, REPO, SAMPLE, SYSICO, SYSLOGO, TECH } from '../data/index.js';
import { focusOn, tween, view } from '../map/camera.js';
import { PICTOGRAMS, logoTag } from '../map/icons.js';
import { render } from '../map/render.js';
import { graphOf } from '../model/graph.js';
import { LANGUAGES, LANGUAGE_LOGOS, logoFor, servicesAbove } from '../model/tech.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';

/** The headings, and which pieces go under each. The first match wins. */
const STACK_GROUPS = [
  ['Languages and runtimes', /^(Node|Go |Python|TypeScript)/],
  ['Frameworks', /^(React|Express|Fastify|NestJS|FastAPI|Vite|TanStack|chi|node-cron|Jinja)/],
  ['Data', /^(PostgreSQL|Prisma|pgBouncer|Redis)/],
  ['Messaging and jobs', /^(BullMQ|Celery|Webhooks|Redis sessions)/],
  ['Libraries', /./],
];

/**
 * List every piece of technology every service uses.
 *
 * Returns
 * -------
 * Array<Object>
 *     `id`, the service, `x`, the piece as written, and its `name` and `ver` apart.
 */
function stackItems() {
  const out = [];
  for (const [id, t] of Object.entries(TECH)) {
    if (t.l === 'ext') continue;
    for (const x of t.s)
      out.push({
        id,
        x,
        name: x.replace(/ v?\d[\d.]*( \w+)?$/, '').replace(/ \d.*$/, ''),
        ver: (x.match(/\d[\d.]*/) || [''])[0],
      });
  }
  return out;
}

/**
 * Name a service.
 *
 * Parameters
 * ----------
 * id : string
 *     Its id.
 *
 * Returns
 * -------
 * string
 *     The name on its box, or the id when it has none.
 */
const serviceLabel = id => {
  const n = G.system.nodes.find(m => m.id === id);
  return n ? n.label : id;
};

/**
 * Add a value to a list in a group.
 *
 * Parameters
 * ----------
 * groups : Object
 *     Lists by key.
 * key : string
 *     The group.
 * value : *
 *     What to add.
 *
 * Returns
 * -------
 * number
 *     How many the list holds.
 */
const pushTo = (groups, key, value) => (groups[key] ??= []).push(value);

/**
 * Drop repeats from a list.
 *
 * Parameters
 * ----------
 * list : Array
 *     The list.
 *
 * Returns
 * -------
 * Array
 *     The same, each value once.
 */
const unique = list => [...new Set(list)];

/**
 * Write a logo, or an empty space as large as one.
 *
 * Parameters
 * ----------
 * logo : string|null
 *     The logo's name in `LOGO`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
const logoSlot = logo => (logo ? logoTag(logo) : '<span class="lgt none"></span>');

/** Where the facts of a real map come from. */
const FOUND_IN =
  'From the settings files in the repo (package.json, Dockerfile and the like) and the packages the code calls. A service that Whorl doesn’t know, or that is called by its address alone, isn’t shown. Logos: Simple Icons (CC0); marks belong to their owners.';

/** Draw the tab. */
export function drawStack() {
  if (!G.system) {
    $('pStack').innerHTML =
      '<div class="dh"><h2 style="flex:1">Tech stack</h2></div><p class="empty">This map doesn’t say what the app is built with yet. That comes with the System layer.</p>';
    return;
  }
  const items = stackItems(),
    here = S.cur === 'system' ? [S.selNode].filter(Boolean) : servicesAbove(S.cur),
    part = here
      .filter(id => TECH[id])
      .map(serviceCard)
      .join('');
  $('pStack').innerHTML =
    `<div class="dh"><h2 style="flex:1">Tech stack</h2>${SAMPLE ? '<span class="pill base">sample data</span>' : ''}</div>` +
    (part
      ? `<p class="slab">This part of the codebase</p>${part}`
      : '<p class="note">Pick a box to see the stack of that part of the codebase. Below is the whole system.</p>') +
    `<p class="slab">Whole system · ${esc(G.system.title)}</p>` +
    [totals(items), versionDrift(items), categories(items), externalServices(), reposRead()].join('') +
    (SAMPLE ? '<p class="note">From the manifests and lockfiles in each repo the indexer is given (package.json, go.mod, pyproject.toml, Terraform), joined by service name; hosting comes from production service tags. Services seen only in traces show up without a repo. Logos: Simple Icons (CC0); marks belong to their owners.</p>' : `<p class="note">${FOUND_IN}</p>`);
  $('pStack')
    .querySelectorAll('[data-sgo]')
    .forEach(b => (b.onclick = () => showService(b.dataset.sgo)));
}

/**
 * Write a button that shows a service on the map.
 *
 * Parameters
 * ----------
 * id : string
 *     The service's id.
 *
 * Returns
 * -------
 * string
 *     HTML. It only works on the System picture.
 */
function serviceButton(id) {
  return `<button class="ssvc" data-sgo="${esc(id)}"${S.cur === 'system' ? '' : ' disabled'}>${SYSLOGO[id] ? logoTag(SYSLOGO[id], 'sm') : ''}${esc(serviceLabel(id))}</button>`;
}

/**
 * Write what one service is built with and what it talks to.
 *
 * Parameters
 * ----------
 * id : string
 *     The service's id.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function serviceCard(id) {
  const t = TECH[id],
    [repo, folder, branch] = REPO[id] || [],
    [language] = LANGUAGES[t.l] || ['External'],
    wires = G.system.edges.filter(e => e.f === id || e.t === id),
    talks = unique(wires.map(e => (e.f === id ? e.t : e.f)));
  const from = repo
    ? `<span class="repo">⎇ ${esc(repo)}</span> ${esc(folder)} · ${esc(branch)}`
    : 'external service · no repo';
  return `<div class="spart"><div class="sph">${SYSLOGO[id] ? logoTag(SYSLOGO[id], 'lg') : '<span class="lgt lg none"></span>'}<div><h3>${esc(serviceLabel(id))}</h3><p class="meta">${from}</p></div></div>
  <dl class="sdl"><dt>Language</dt><dd>${LANGUAGE_LOGOS[t.l] ? logoTag(LANGUAGE_LOGOS[t.l], 'sm') : ''}${esc(language)}</dd><dt>Runs on</dt><dd>${esc(t.rt)}</dd></dl>
  <ul class="tlist">${t.s.map(x => `<li>${logoSlot(logoFor(x))}${esc(x)}</li>`).join('')}</ul>
  ${talks.length ? `<h4>Talks to</h4><div class="schips">${talks.map(serviceButton).join('')}</div>` : ''}</div>`;
}

/**
 * List the services nobody here wrote.
 *
 * Returns
 * -------
 * Array<Array>
 *     Their ids and entries in `TECH`.
 */
const externals = () => Object.entries(TECH).filter(([, t]) => t.l === 'ext');

/**
 * List the repos and the services in each.
 *
 * Returns
 * -------
 * Array<Array>
 *     Each repo's name and its services' ids.
 */
function reposById() {
  const repos = {};
  Object.entries(REPO).forEach(([id, [repo]]) => pushTo(repos, repo, id));
  return Object.entries(repos);
}

/**
 * Write the four numbers at the top.
 *
 * Parameters
 * ----------
 * items : Array<Object>
 *     From `stackItems`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function totals(items) {
  const languages = new Set(items.filter(i => /^(TypeScript|Go |Python)/.test(i.x)).map(i => i.name.split(' ')[0])),
    external = externals().length;
  if (items.some(i => /^Node/.test(i.x) && TECH[i.id].l === 'node')) languages.add('JavaScript');
  const cell = (n, name) => `<div><b>${n}</b><span>${name}</span></div>`;
  return `<div class="ssum">${cell(reposById().length, 'repos')}${cell(Object.keys(TECH).length - external, 'services')}${cell(languages.size, 'languages')}${cell(external, 'external APIs')}</div>`;
}

/**
 * List what runs in more than one version.
 *
 * Parameters
 * ----------
 * items : Array<Object>
 *     From `stackItems`.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing when every version agrees.
 */
function versionDrift(items) {
  const byName = {};
  items.filter(i => i.ver).forEach(i => pushTo(byName, i.name, i));
  const drifted = Object.entries(byName).filter(([, uses]) => unique(uses.map(i => i.ver)).length > 1);
  if (!drifted.length) return '';
  const row = ([name, uses]) => `<li><b>${esc(name)}</b> ${whoRunsWhat(uses)}</li>`;
  return `<div class="fact sdrift"><div class="lab"><b>Version drift across repos</b></div><ul class="why">${drifted.map(row).join('')}</ul></div>`;
}

/**
 * Say which services are on which version, the odd ones out first.
 *
 * Parameters
 * ----------
 * uses : Array<Object>
 *     The items of one piece of technology.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function whoRunsWhat(uses) {
  const byVersion = {};
  uses.forEach(i => pushTo(byVersion, i.ver, serviceLabel(i.id)));
  return Object.entries(byVersion)
    .sort((a, b) => a[1].length - b[1].length)
    .map(([version, services]) => {
      const who = services.length > 2 ? `${services.length} services` : services.map(esc).join(' and ');
      return `<b class="sver drift">${esc(version)}</b> in ${who}`;
    })
    .join(', ');
}

/**
 * Write everything under its headings.
 *
 * Parameters
 * ----------
 * items : Array<Object>
 *     From `stackItems`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function categories(items) {
  let left = items;
  return STACK_GROUPS.map(([title, pattern]) => {
    const byName = {};
    left.filter(i => pattern.test(i.x)).forEach(i => pushTo(byName, i.name, i));
    left = left.filter(i => !pattern.test(i.x));
    const rows = Object.entries(byName).map(techRow).join('');
    return rows && `<section class="scat"><h4>${title}</h4>${rows}</section>`;
  }).join('');
}

/**
 * Write one piece of technology and who uses it.
 *
 * Parameters
 * ----------
 * entry : Array
 *     Its name and its items.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function techRow([name, uses]) {
  const versions = unique(uses.map(i => i.ver).filter(Boolean)),
    tag = versions.length
      ? `<span class="sver${versions.length > 1 ? ' drift' : ''}">${esc(versions.join(' / '))}</span>`
      : '';
  return `<div class="srow">${logoSlot(logoFor(uses[0].x))}<span class="snm"><b>${esc(name)}</b>${tag}</span><span class="sused">${unique(
    uses.map(i => i.id),
  )
    .map(serviceButton)
    .join('')}</span></div>`;
}

/**
 * Write the list of external services.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function externalServices() {
  const pictogram = id => {
    const d = PICTOGRAMS[SYSICO[id]];
    return `<span class="lgt gen">${d ? `<svg viewBox="0 0 24 24"><path d="${d}"/></svg>` : ''}</span>`;
  };
  const row = ([id, t]) =>
    `<div class="srow">${SYSLOGO[id] ? logoTag(SYSLOGO[id]) : pictogram(id)}<span class="snm"><b>${esc(serviceLabel(id))}</b><span class="sver">${esc(t.s.join(' · '))}</span></span><span class="sused">${serviceButton(id)}</span></div>`;
  return `<section class="scat"><h4>External services</h4>${externals().map(row).join('')}</section>`;
}

/** The sign for a repo. */
const BRANCH_ICON =
  '<span class="lgt gen"><svg viewBox="0 0 24 24"><path d="M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9"/></svg></span>';

/**
 * Write the list of repos.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function reposRead() {
  const row = ([repo, ids]) =>
    `<div class="srow">${BRANCH_ICON}<span class="snm"><b>${esc(repo)}</b><span class="sver">${unique(
      ids.map(id => REPO[id][2]),
    )
      .map(esc)
      .join(', ')}</span></span><span class="sused">${ids.map(serviceButton).join('')}</span></div>`;
  return `<section class="scat"><h4>Repos read</h4>${reposById().map(row).join('')}</section>`;
}

/**
 * Select a service on the map and move to it.
 *
 * Parameters
 * ----------
 * id : string
 *     The service's id.
 */
function showService(id) {
  const n = graphOf(S.cur).nodes.find(m => m.id === id);
  if (!n) return;
  S.selNode = id;
  S.focus = id;
  render();
  refresh();
  tween(focusOn(n, Math.max(view.k, 0.8)), 320);
  if (S.mobile && S.snap !== 'peek') {
    S.snap = 'peek';
    layout(false);
  }
}
