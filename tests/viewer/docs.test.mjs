/** Every file, function and table in the page's code says what it is for, and every code folder has a README. */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { parse } from 'acorn';

/** The repo's root. */
const root = fileURLToPath(new URL('../../', import.meta.url));

/** Folders that hold nothing we wrote. */
const SKIPPED = ['node_modules', '__pycache__', 'fonts'];

/**
 * List the files in a folder and everything below it.
 *
 * Parameters
 * ----------
 * dir : string
 *     The folder, from the root.
 *
 * Returns
 * -------
 * Array<string>
 *     Their paths from the root, sorted.
 */
const walk = dir => fs.readdirSync(root + dir, { withFileTypes: true }).filter(e => !SKIPPED.includes(e.name))
  .flatMap(e => (e.isDirectory() ? walk(`${dir}/${e.name}`) : [`${dir}/${e.name}`])).sort();

/** Every JavaScript file we wrote. */
const scripts = [...walk('viewer/src'), 'viewer/build.mjs', ...walk('fixtures'), ...walk('tests/viewer')].filter(f => /\.m?js$/.test(f));

/**
 * Read a doc comment laid out like a NumPy docstring.
 *
 * Parameters
 * ----------
 * comment : string
 *     What is between the comment's marks.
 *
 * Returns
 * -------
 * Object
 *     The lines of each section that aren't indented, by its title. The summary is under `''`.
 */
function sections(comment) {
  const lines = comment.split('\n').map(line => line.replace(/^\s*\* ?/, '').trimEnd()), found = { '': [] };
  let title = '';
  lines.forEach((line, i) => {
    if (/^-{3,}$/.test(line)) return;
    if (/^-{3,}$/.test(lines[i + 1] ?? '')) found[title = line] = [];
    else if (line && !line.startsWith(' ')) found[title].push(line);
  });
  return found;
}

/**
 * Find out whether a function gives something back.
 *
 * Parameters
 * ----------
 * fn : Object
 *     A function in acorn's tree.
 *
 * Returns
 * -------
 * string
 *     `yes`, `no`, or `maybe` when all it returns is what another function gives it.
 */
function returns(fn) {
  if (fn.type === 'ArrowFunctionExpression' && fn.expression) return 'maybe';
  let answer = 'no';
  const look = node => {
    if (!node || typeof node !== 'object') return;
    if (node !== fn.body && /Function/.test(node.type ?? '')) return;
    if (node.type === 'ReturnStatement' && node.argument) {
      if (node.argument.type !== 'CallExpression') answer = 'yes';
      else if (answer === 'no') answer = 'maybe';
    }
    Object.values(node).forEach(look);
  };
  look(fn.body);
  return answer;
}

/**
 * Compare a function's doc comment with the function.
 *
 * Parameters
 * ----------
 * fn : Object
 *     A function in acorn's tree.
 * doc : Object
 *     Its comment, from `sections`.
 *
 * Returns
 * -------
 * Array<string>
 *     What is wrong. A parameter that is taken apart in the signature may have any name.
 */
function mismatches(fn, doc) {
  const wrong = [], given = returns(fn);
  const taken = fn.params.map(p => (p.type === 'AssignmentPattern' ? p.left : p))
    .map(p => (p.type === 'RestElement' ? `...${p.argument.name}` : p.name));
  const named = (doc.Parameters ?? []).flatMap(line => line.split(' : ')[0].split(', '));
  if (taken.length !== named.length || taken.some((name, i) => name && name !== named[i])) {
    wrong.push(`takes (${taken.map(name => name ?? '{}').join(', ')}) but documents (${named.join(', ')})`);
  }
  if (fn.generator !== !!doc.Yields) wrong.push(fn.generator ? 'has no Yields' : 'yields nothing');
  if (given === 'yes' && !doc.Returns) wrong.push('has no Returns');
  if (given === 'no' && doc.Returns) wrong.push('returns nothing');
  return wrong;
}

/**
 * Check every doc comment in a file.
 *
 * Parameters
 * ----------
 * file : string
 *     Its path from the root.
 *
 * Returns
 * -------
 * Array<string>
 *     What is wrong, as `file:line name: problem`.
 */
function check(file) {
  const code = fs.readFileSync(root + file, 'utf8'), comments = [];
  const tree = parse(code, { ecmaVersion: 'latest', sourceType: 'module', locations: true, onComment: comments });
  const wrong = code.startsWith('/**') ? [] : [`${file}:1 doesn't open with a comment that says what the file holds`];
  for (const statement of tree.body) {
    const declared = statement.declaration ?? statement;
    const [first] = declared.type === 'VariableDeclaration' ? declared.declarations : [declared];
    if (!first.id?.name) continue;
    const fn = [first, first.init].find(node => /Function/.test(node?.type));
    const comment = comments.find(c => c.value.startsWith('*') && c.end < statement.start && !code.slice(c.end, statement.start).trim());
    const problems = !comment ? ['has no doc comment'] : fn ? mismatches(fn, sections(comment.value)) : [];
    wrong.push(...problems.map(problem => `${file}:${statement.loc.start.line} ${first.id.name}: ${problem}`));
  }
  return wrong;
}

test('every function and table has a doc comment that matches it', () => assert.deepEqual(scripts.flatMap(check), []));

test('every code folder has a README that names each of its files', () => {
  const code = [...walk('viewer/src'), ...walk('engine'), ...walk('tests/viewer')]
    .filter(f => /\.(m?js|css|py|schema\.json)$/.test(f) && !/__init__|\/test_|\/rules\/fixtures\//.test(f));
  const missing = code.filter(file => {
    const readme = `${root}${path.dirname(file)}/README.md`;
    return !fs.existsSync(readme) || !fs.readFileSync(readme, 'utf8').includes(path.basename(file));
  });
  assert.deepEqual(missing, []);
});

test('every link in a README or a page of the docs leads to a file', () => {
  const readmes = ['engine', 'viewer/src', 'tests', 'fixtures'].flatMap(walk).filter(f => f.endsWith('README.md')).concat('viewer/README.md', 'README.md', 'docs/what-whorl-looks-for.md');
  const broken = readmes.flatMap(file => [...fs.readFileSync(root + file, 'utf8').matchAll(/\]\((?!https?:)([^)#]+)/g)]
    .filter(([, to]) => !fs.existsSync(path.join(root, path.dirname(file), to))).map(([, to]) => `${file}: ${to}`));
  assert.deepEqual(broken, []);
});
