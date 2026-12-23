// PRD.md, "Look": colours, type, corners and shadows come from the design system's copy in viewer/src/design/, and from nowhere else.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const src = fileURLToPath(new URL('../../viewer/src/', import.meta.url));
const read = name => fs.readFileSync(src + name, 'utf8');
const list = (dir, ext) => fs.readdirSync(src + dir).filter(f => f.endsWith(ext)).sort().map(f => dir + f);
const scripts = fs.readdirSync(src, { recursive: true }).filter(f => f.endsWith('.js')).map(f => f.replaceAll('\\', '/')).sort();
const styles = list('styles/', '.css'), code = [...scripts, 'index.html'];

/** Every match of `pattern`, as "file:line match". */
const found = (files, pattern) => files.flatMap(file => read(file).split('\n').flatMap((line, i) => [...line.matchAll(pattern)].map(m => `${file}:${i + 1} ${m[0]}`)));

const COLOUR = /#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})\b(?![-\w])|\b(?:rgb|hsl|oklch)a?\(/gi;

test('no style sheet has a colour of its own', () => assert.deepEqual(found(styles, COLOUR), []));

test('no style sheet names a font', () => {
  assert.deepEqual(found(styles, /font(?:-family)?:[^;}]*(?:Urbanist|mono(?:space)?\b(?!\))|sans-serif|system-ui)[^;}]*/g).filter(l => !/var\(--font-/.test(l)), []);
});

test('no style sheet picks a corner in pixels', () => assert.deepEqual(found(styles, /border(?:-[a-z]+)*-radius:[^;}]*?(?<![\d.])(?!0)\d+px[^;}]*/g), []));

test('a shadow is a token, unless it is a hairline inside the edge', () => {
  const drawn = found(styles, /box-shadow:[^;}]*\dpx[^;}]*/g);
  assert.deepEqual(drawn.filter(l => !/box-shadow:inset 0 (?:0 0 )?[\d.]+(?:px)? /.test(l)), []);
});

test('the scripts and the page have no colour of their own but a brand\'s', () => {
  const own = found(code, /.*(?:['": (=]#(?:[0-9a-f]{3}|[0-9a-f]{6})['"; )]|\b(?:rgb|hsl)a?\().*/gi)
    // A technology's dot, such as ts: ['TypeScript', '#3178c6'], and what the browser paints its own bar with before the page loads.
    .filter(l => !/ \w+: \['[^']+', '#\w{6}'\],$/.test(l) && !/<meta name="theme-color"/.test(l));
  assert.deepEqual(own, []);
});

test('dashed edges are kept for what Claude says', () => {
  const dashed = found(styles, /[^{}]*\{[^}]*(?:dashed)[^}]*\}/g);
  assert.deepEqual(dashed.filter(l => !/claude|claim|guess/.test(l)), []);
});

test('every variable the page uses is defined', () => {
  const html = read('../dist/index.html'), used = new Set([...html.matchAll(/var\((--[a-z0-9-]*[a-z0-9])\s*[,)]/g)].map(m => m[1]));
  const set = new Set([...html.matchAll(/(--[a-z0-9-]+)\s*:|setProperty\(\s*['"](--[a-z0-9-]+)/g)].map(m => m[1] ?? m[2]));
  assert.deepEqual([...used].filter(name => !set.has(name)).sort(), []);
});
