import { TECH } from '../data/index.js';
import { parentsOf } from './graph.js';

export const LANGUAGES = {
  ts: ['TypeScript', '#3178c6'],
  node: ['Node.js', '#5fa04e'],
  go: ['Go', '#00add8'],
  py: ['Python', '#3776ab'],
  pg: ['PostgreSQL', '#4169e1'],
  redis: ['Redis', '#dc382d'],
  ext: ['External', '#8b95a1'],
};

export const LANGUAGE_LOGOS = {
  ts: 'typescript',
  node: 'nodedotjs',
  go: 'go',
  py: 'python',
  pg: 'postgresql',
  redis: 'redis',
};

const LOGO_RULES = [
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

export const logoFor = t => {
  for (const [r, sl] of LOGO_RULES) if (r.test(t)) return sl;
  return null;
};

export const techOf = (gid, n) => (gid === 'system' ? TECH[n.id] : null);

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
