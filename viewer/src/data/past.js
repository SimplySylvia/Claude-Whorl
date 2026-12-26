/** Turn a map into the map of an older commit, from what `whorl history` keeps of each one. */

/** A map with nothing on it, which `whole.js` starts from. */
export const NOTHING = { map: { rest: {}, pictures: new Map(), sources: {} }, findings: { rules: {}, findings: [] } };

/**
 * Unpack what a script of `.whorl/history/` holds.
 *
 * Parameters
 * ----------
 * packed : string
 *     JSON, packed with zlib and written in base64.
 *
 * Returns
 * -------
 * Promise<Object>
 *     The value.
 */
export async function unpack(packed) {
  const bytes = Uint8Array.from(atob(packed), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).json();
}

/**
 * Change a list.
 *
 * Parameters
 * ----------
 * items : Array<string>
 *     The list.
 * edits : Array<Array>
 *     `[at, count, items]` for each: from place `at`, take `count` away and put `items` there. The last place comes first.
 *
 * Returns
 * -------
 * Array<string>
 *     The other list. The first stays as it was.
 */
function edited(items, edits) {
  let list = items;
  for (const [at, count, added] of edits) list = [...list.slice(0, at), ...added, ...list.slice(at + count)];
  return list;
}

/**
 * Go one commit back.
 *
 * Parameters
 * ----------
 * from : Object
 *     A commit: its `map`, from `takeApart`, and its `findings`, the parsed findings.json.
 * step : Object
 *     What turns it into the commit before it, from `engine/whorl_core/history/changes.py`.
 *
 * Returns
 * -------
 * Object
 *     The commit before it, in the same form. What is the same is the same object in both.
 */
export function stepBack({ map, findings }, step) {
  const pictures = new Map(step.pictures.map(picture => [picture.graph.id, picture])),
    was = new Map(findings.findings.map(f => [f.id, f])),
    found = new Map(step.findings.map(f => [f.id, f])),
    lines = file => map.sources[file]?.lines ?? [],
    source = file => (step.lines[file] ? { start_line: 1, lines: edited(lines(file), step.lines[file]) } : (map.sources[file] ?? { start_line: 1, lines: [] }));
  return {
    map: {
      rest: step.rest,
      pictures: new Map(edited([...map.pictures.keys()], step.order).map(id => [id, pictures.get(id) ?? map.pictures.get(id)])),
      sources: Object.fromEntries(edited(Object.keys(map.sources), step.files).map(file => [file, source(file)])),
    },
    findings: { ...findings, findings: edited([...was.keys()], step.found).map(id => found.get(id) ?? was.get(id)) },
  };
}

/**
 * Take from another map every part that is the same there, so that the page needn't read it or lay it out again.
 *
 * Parameters
 * ----------
 * map : Object
 *     A map, from `takeApart`.
 * other : Object
 *     The other map.
 *
 * Returns
 * -------
 * Object
 *     The first map, made of parts of the other where it can be. The names that Claude gave are only in the other.
 */
export function shareParts(map, other) {
  const facts = part => JSON.stringify(part, (key, value) => (key.startsWith('llm_') ? undefined : value)),
    shared = (mine, theirs) => (theirs && facts(mine) === facts(theirs) ? theirs : mine);
  return {
    rest: map.rest,
    pictures: new Map([...map.pictures].map(([id, picture]) => [id, shared(picture, other.pictures.get(id))])),
    sources: Object.fromEntries(Object.entries(map.sources).map(([file, source]) => [file, shared(source, other.sources[file])])),
  };
}

/**
 * Put what people and Claude said about today's findings on the same findings in the past.
 *
 * Parameters
 * ----------
 * findings : Object
 *     The findings of an old commit.
 * today : Object
 *     The findings of the newest map.
 *
 * Returns
 * -------
 * Object
 *     The old ones, dismissed where they are today and with today's explanation.
 */
export function withVerdicts(findings, today) {
  const now = new Map(today.findings.map(f => [f.id, f]));
  const judged = f => {
    const { status, dismiss, triage } = now.get(f.id) ?? f;
    return { ...f, status, ...(dismiss && { dismiss }), ...(triage && { triage }) };
  };
  return { ...findings, findings: findings.findings.map(judged) };
}

/**
 * List the files whose code differs between two maps.
 *
 * Parameters
 * ----------
 * a : Object
 *     A map, from `takeApart`.
 * b : Object
 *     Another.
 *
 * Returns
 * -------
 * Set<string>
 *     Their paths, with those that only one of the two has.
 */
export function changedFiles(a, b) {
  const files = new Set([...Object.keys(a.sources), ...Object.keys(b.sources)]);
  return new Set([...files].filter(file => a.sources[file] !== b.sources[file]));
}
