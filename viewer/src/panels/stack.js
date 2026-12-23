import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { G, REPO, SYSICO, SYSLOGO, TECH } from '../data/index.js';
import { focusOn, tween, view } from '../map/camera.js';
import { PICTOGRAMS, logoTag } from '../map/icons.js';
import { render } from '../map/render.js';
import { graphOf } from '../model/graph.js';
import { LANGUAGES, LANGUAGE_LOGOS, logoFor, servicesAbove } from '../model/tech.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';

/* ---------- Stack tab (v4.16): the tech stack of this part of the codebase, then of the whole system, joined across repos ---------- */
const STACK_GROUPS = [
  ['Languages and runtimes', /^(Node|Go |Python|TypeScript)/],
  ['Frameworks', /^(React|Express|Fastify|NestJS|FastAPI|Vite|TanStack|chi|node-cron|Jinja)/],
  ['Data', /^(PostgreSQL|Prisma|pgBouncer|Redis)/],
  ['Messaging and jobs', /^(BullMQ|Celery|Webhooks|Redis sessions)/],
  ['Libraries', /./],
];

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

const serviceLabel = id => {
  const n = G.system.nodes.find(m => m.id === id);
  return n ? n.label : id;
};

export function drawStack() {
  const items = stackItems(),
    here = S.cur === 'system' ? (S.selNode ? [S.selNode] : []) : servicesAbove(S.cur),
    ext = Object.entries(TECH).filter(([, t]) => t.l === 'ext');
  const repos = {};
  for (const [id, r] of Object.entries(REPO)) (repos[r[0]] = repos[r[0]] || []).push(id);
  const langs = new Set(items.filter(i => /^(TypeScript|Go |Python)/.test(i.x)).map(i => i.name.split(' ')[0]));
  if (items.some(i => /^Node/.test(i.x) && TECH[i.id].l === 'node')) langs.add('JavaScript');
  const svc = id =>
    `<button class="ssvc" data-sgo="${esc(id)}"${S.cur === 'system' ? '' : ' disabled'}>${SYSLOGO[id] ? logoTag(SYSLOGO[id], 'sm') : ''}${esc(serviceLabel(id))}</button>`;
  /* this part of the codebase */
  const part = here
    .filter(id => TECH[id])
    .map(id => {
      const t = TECH[id],
        r = REPO[id],
        L = LANGUAGES[t.l] || ['External', ''];
      const talks = [
        ...new Set(G.system.edges.filter(e => e.f === id || e.t === id).map(e => (e.f === id ? e.t : e.f))),
      ];
      return `<div class="spart"><div class="sph">${SYSLOGO[id] ? logoTag(SYSLOGO[id], 'lg') : '<span class="lgt lg none"></span>'}<div><h3>${esc(serviceLabel(id))}</h3><p class="meta">${r ? `<span class="repo">⎇ ${esc(r[0])}</span> ${esc(r[1])} · ${esc(r[2])}` : 'external service · no repo'}</p></div></div>
  <dl class="sdl"><dt>Language</dt><dd>${LANGUAGE_LOGOS[t.l] ? logoTag(LANGUAGE_LOGOS[t.l], 'sm') : ''}${esc(L[0])}</dd><dt>Runs on</dt><dd>${esc(t.rt)}</dd></dl>
  <ul class="tlist">${t.s.map(x => `<li>${logoFor(x) ? logoTag(logoFor(x)) : '<span class="lgt none"></span>'}${esc(x)}</li>`).join('')}</ul>
  ${talks.length ? `<h4>Talks to</h4><div class="schips">${talks.map(svc).join('')}</div>` : ''}</div>`;
    })
    .join('');
  /* whole system, by category */
  const used = new Set();
  const cats = STACK_GROUPS.map(([cn, re]) => {
    const g = {};
    items
      .filter(i => !used.has(i) && re.test(i.x))
      .forEach(i => {
        used.add(i);
        (g[i.name] = g[i.name] || []).push(i);
      });
    const rows = Object.entries(g);
    if (!rows.length) return '';
    return `<section class="scat"><h4>${cn}</h4>${rows
      .map(([nm, is]) => {
        const vs = [...new Set(is.map(i => i.ver).filter(Boolean))],
          sl = logoFor(is[0].x);
        return `<div class="srow">${sl ? logoTag(sl) : '<span class="lgt none"></span>'}<span class="snm"><b>${esc(nm)}</b>${vs.length ? `<span class="sver${vs.length > 1 ? ' drift' : ''}">${esc(vs.join(' / '))}</span>` : ''}</span><span class="sused">${is
          .map(i => i.id)
          .filter((v, k, a) => a.indexOf(v) === k)
          .map(svc)
          .join('')}</span></div>`;
      })
      .join('')}</section>`;
  }).join('');
  /* version drift across repos */
  const byName = {};
  items.forEach(i => {
    if (i.ver) (byName[i.name] = byName[i.name] || []).push(i);
  });
  const drift = Object.entries(byName).filter(([, is]) => new Set(is.map(i => i.ver)).size > 1);
  $('pStack').innerHTML =
    `<div class="dh"><h2 style="flex:1">Tech stack</h2><span class="pill base">sample data</span></div>
 ${part ? `<p class="slab">This part of the codebase</p>${part}` : `<p class="note">Pick a box to see the stack of that part of the codebase. Below is the whole system.</p>`}
 <p class="slab">Whole system · ${esc(G.system.title)}</p>
 <div class="ssum"><div><b>${Object.keys(repos).length}</b><span>repos</span></div><div><b>${Object.keys(TECH).length - ext.length}</b><span>services</span></div><div><b>${langs.size}</b><span>languages</span></div><div><b>${ext.length}</b><span>external APIs</span></div></div>
 ${
   drift.length
     ? `<div class="fact sdrift"><div class="lab"><b>Version drift across repos</b></div><ul class="why">${drift
         .map(
           ([nm, is]) =>
             `<li><b>${esc(nm)}</b> ${(() => {
               const bv = {};
               is.forEach(i => (bv[i.ver] = bv[i.ver] || []).push(serviceLabel(i.id)));
               return Object.entries(bv)
                 .sort((x, y) => x[1].length - y[1].length)
                 .map(
                   ([v, ns]) =>
                     `<b class="sver drift">${esc(v)}</b> in ${ns.length > 2 ? ns.length + ' services' : ns.map(esc).join(' and ')}`,
                 )
                 .join(', ');
             })()}</li>`,
         )
         .join('')}</ul></div>`
     : ''
 }
 ${cats}
 <section class="scat"><h4>External services</h4>${ext.map(([id, t]) => `<div class="srow">${SYSLOGO[id] ? logoTag(SYSLOGO[id]) : `<span class="lgt gen">${PICTOGRAMS[SYSICO[id]] ? `<svg viewBox="0 0 24 24"><path d="${PICTOGRAMS[SYSICO[id]]}"/></svg>` : ''}</span>`}<span class="snm"><b>${esc(serviceLabel(id))}</b><span class="sver">${esc(t.s.join(' · '))}</span></span><span class="sused">${svc(id)}</span></div>`).join('')}</section>
 <section class="scat"><h4>Repos read</h4>${Object.entries(repos)
   .map(
     ([r, ids]) =>
       `<div class="srow"><span class="lgt gen"><svg viewBox="0 0 24 24"><path d="M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9"/></svg></span><span class="snm"><b>${esc(r)}</b><span class="sver">${[...new Set(ids.map(i => REPO[i][2]))].map(esc).join(', ')}</span></span><span class="sused">${ids.map(svc).join('')}</span></div>`,
   )
   .join('')}</section>
 <p class="note">From the manifests and lockfiles in each repo the indexer is given (package.json, go.mod, pyproject.toml, Terraform), joined by service name; hosting comes from Datadog service tags. Services seen only in traces show up without a repo. Logos: Simple Icons (CC0); marks belong to their owners.</p>`;
  $('pStack')
    .querySelectorAll('[data-sgo]')
    .forEach(
      b =>
        (b.onclick = () => {
          const id = b.dataset.sgo,
            nd = graphOf(S.cur).nodes.find(m => m.id === id);
          if (!nd) return;
          S.selNode = id;
          S.focus = id;
          render();
          refresh();
          tween(focusOn(nd, Math.max(view.k, 0.8)), 320);
          if (S.mobile && S.snap !== 'peek') {
            S.snap = 'peek';
            layout(false);
          }
        }),
    );
}
