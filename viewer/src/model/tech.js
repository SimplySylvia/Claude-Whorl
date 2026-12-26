/** What each part is built with, and which logo stands for it. */

import { TECH } from '../data/index.js';
import { parentsOf } from './graph.js';

/** The name and colour of each language or store, by the short name used in `TECH`. */
export const LANGUAGES = {
  ts: ['TypeScript', '#3178c6'],
  node: ['Node.js', '#5fa04e'],
  go: ['Go', '#00add8'],
  py: ['Python', '#3776ab'],
  pg: ['PostgreSQL', '#4169e1'],
  redis: ['Redis', '#dc382d'],
  db: ['Database', '#8b95a1'],
  queue: ['Queue', '#8b95a1'],
  ext: ['External', '#8b95a1'],
};

/** The logo of each language or store, by the same short name. */
export const LANGUAGE_LOGOS = {
  ts: 'typescript',
  node: 'nodedotjs',
  go: 'go',
  py: 'python',
  pg: 'postgresql',
  redis: 'redis',
};

/** Which logo a piece of technology gets, by how its name begins. The first match wins. */
const LOGO_RULES = [
  [/^Next\.js/, 'nextdotjs'],
  [/^Django/, 'django'],
  [/^Flask/, 'flask'],
  [/^Angular/, 'angular'],
  [/^Vue/, 'vuedotjs'],
  [/^Hono/, 'hono'],
  [/^Cloudflare\ Workers/, 'cloudflareworkers'],
  [/^React\ Router/, 'reactrouter'],
  [/^Astro/, 'astro'],
  [/^Expo/, 'expo'],
  [/^Tauri/, 'tauri'],
  [/^Svelte/, 'svelte'],
  [/^Nuxt/, 'nuxt'],
  [/^Remix/, 'remix'],
  [/^Koa/, 'koa'],
  [/^Electron/, 'electron'],
  [/^MongoDB/, 'mongodb'],
  [/^ClickHouse/, 'clickhouse'],
  [/^MySQL/, 'mysql'],
  [/^SQLite/, 'sqlite'],
  [/^Supabase/, 'supabase'],
  [/^Firebase/, 'firebase'],
  [/^Elasticsearch/, 'elasticsearch'],
  [/^Meilisearch/, 'meilisearch'],
  [/^Kafka/, 'apachekafka'],
  [/^RabbitMQ/, 'rabbitmq'],
  [/^Sentry/, 'sentry'],
  [/^PostHog/, 'posthog'],
  [/^Mixpanel/, 'mixpanel'],
  [/^Resend/, 'resend'],
  [/^Clerk/, 'clerk'],
  [/^Auth0/, 'auth0'],
  [/^Anthropic/, 'anthropic'],
  [/^Google\ AI/, 'googlegemini'],
  [/^Sanity/, 'sanity'],
  [/^Linear/, 'linear'],
  [/^React/, 'react'],
  [/^TypeScript/, 'typescript'],
  [/^Vite/, 'vite'],
  [/^TanStack/, 'reactquery'],
  [/^Node/, 'nodedotjs'],
  [/^Express/, 'express'],
  [/^zod/, 'zod'],
  [/^Go /, 'go'],
  [/^JWT/, 'jsonwebtokens'],
  [/Redis|ioredis/, 'redis'],
  [/^Fastify/, 'fastify'],
  [/^Prisma/, 'prisma'],
  [/^NestJS/, 'nestjs'],
  [/stripe|^Payments/i, 'stripe'],
  [/^PostgreSQL/, 'postgresql'],
  [/^Python/, 'python'],
  [/^Celery/, 'celery'],
  [/^Jinja/, 'jinja'],
  [/^axios/, 'axios'],
  [/^FastAPI/, 'fastapi'],
];

/**
 * Find the logo for a piece of technology.
 *
 * Parameters
 * ----------
 * t : string
 *     Its name and version, such as `Fastify 5`.
 *
 * Returns
 * -------
 * string|null
 *     The logo's name in `LOGO`, or null.
 */
export const logoFor = t => {
  for (const [r, sl] of LOGO_RULES) if (r.test(t)) return sl;
  return null;
};

/**
 * Look up what a service is built with.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * Object|null
 *     The service's entry in `TECH`. Only boxes on the System picture have one.
 */
export const techOf = (gid, n) => (gid === 'system' ? TECH[n.id] : null);

/**
 * List the services a picture is part of.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Array<string>
 *     Ids of boxes on the System picture, nearest first.
 */
export const servicesAbove = gid => {
  if (gid === 'system') return [];
  const out = [],
    seen = new Set(),
    st = [gid];
  while (st.length) {
    const id = st.shift();
    if (seen.has(id)) continue;
    seen.add(id);
    for (const p of parentsOf[id] || []) {
      if (p.g === 'system') {
        if (!out.includes(p.n)) out.push(p.n);
      } else st.push(p.g);
    }
  }
  return out;
};
