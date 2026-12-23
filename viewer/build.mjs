// Builds the viewer into one page with nothing to fetch.
//
//   node build.mjs                          write dist/index.html, which reads data.js beside it
//   node build.mjs --check                  fail if dist/index.html is out of date
//   node build.mjs --with <folder> <page>   write a page that carries the map in <folder>, to look at or to send
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const here = path.dirname(fileURLToPath(import.meta.url));
const at = (...parts) => path.join(here, ...parts);
// Later files override earlier ones, as they did in the demo.
const STYLES = ['base', 'shell', 'views', 'phone', 'map', 'drawing', 'controls', 'motion'];

/** The design system's tokens as CSS variables: dark, then what light changes. */
function tokens() {
  const { color, type, spacing, radius, shadow, size } = JSON.parse(fs.readFileSync(at('src/design/tokens.json'), 'utf8'));
  const all = [...color.tokens, ...spacing.tokens, ...radius.tokens, ...shadow.tokens, ...size.tokens];
  const vars = theme => all
    .map(({ name, value }) => [name, value[theme] ?? (theme === 'dark' && value)])
    .filter(([, value]) => value)
    .map(([name, value]) => `--${name}:${value};`).join('');
  const families = Object.entries(type.families).map(([name, value]) => `--font-${name}:${value};`).join('');
  const faces = type.fonts.map(({ family, file, weight }) => {
    const font = fs.readFileSync(at('src/design/fonts', file)).toString('base64');
    return `@font-face{font-family:"${family}";font-weight:${weight};src:url(data:font/woff2;base64,${font}) format("woff2")}`;
  });
  return `${faces.join('')}:root{color-scheme:dark;${vars('dark')}${families}}:root[data-theme=light]{color-scheme:light;${vars('light')}}`;
}

/** A `</script>` inside a string would end the script tag that carries it. */
const inline = js => `<script>\n${js.replace(/<\/(?=script)/gi, '<\\/').trim()}\n</script>`;

async function page(data) {
  const sheets = ['design/viewer', ...STYLES.map(name => `styles/${name}`)];
  const css = tokens() + sheets.map(name => fs.readFileSync(at('src', `${name}.css`), 'utf8')).join('');
  const options = { minify: true, charset: 'utf8', legalComments: 'none', write: false };
  const js = await build({ ...options, entryPoints: [at('src/main.js')], bundle: true, format: 'iife', target: 'es2022' });
  const styles = await build({ ...options, stdin: { contents: css, loader: 'css' } });
  return fs.readFileSync(at('src/index.html'), 'utf8')
    .replace('<!-- styles -->', () => `<style>\n${styles.outputFiles[0].text.trim()}\n</style>`)
    .replace('<!-- mark -->', () => fs.readFileSync(at('src/design/whorl-mark.svg'), 'utf8').trim().replace(/ role="img" aria-label="Whorl"/, ' class="logo" aria-hidden="true"'))
    .replace('<!-- script -->', () => `${data}\n${inline(js.outputFiles[0].text)}`);
}

const dataScript = folder => {
  const read = name => JSON.stringify(JSON.parse(fs.readFileSync(path.join(folder, name), 'utf8')));
  return `window.WHORL={graph:${read('graph.json')},findings:${read('findings.json')}};`;
};

const [mode, folder, out] = process.argv.slice(2);
const dist = at('dist/index.html');
if (mode === '--with') {
  fs.writeFileSync(out, await page(inline(dataScript(folder))));
} else {
  const html = await page('<script src="data.js"></script>');
  if (mode !== '--check') {
    fs.mkdirSync(path.dirname(dist), { recursive: true });
    fs.writeFileSync(dist, html);
  } else if (!fs.existsSync(dist) || fs.readFileSync(dist, 'utf8') !== html) {
    console.error('viewer/dist/index.html is out of date: run npm --prefix viewer run build');
    process.exitCode = 1;
  }
}
