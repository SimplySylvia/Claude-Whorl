/** The commits on the timeline: which there are, how each is written, and which picture of an older one is the same. */

/** The words for a severity, as the timeline counts them. */
const WORDS = { high: 'high', med: 'medium', low: 'low' };

/**
 * List what the timeline has a mark for, the newest first.
 *
 * Parameters
 * ----------
 * stops : Array<Object>
 *     The commits that `whorl history` has dealt with.
 * live : Object
 *     The newest map: `commit`, which may not be there, and `edited`, whether it also has edits that aren't committed.
 *
 * Returns
 * -------
 * Array<Object>
 *     The first is the newest map, with `live`. When it is of the newest of the commits, it is that one. Else it has a mark
 *     of its own.
 */
export function marksOf(stops, { commit, edited }) {
  const [newest, ...older] = stops;
  if (newest && commit?.id === newest.id && !edited) return [{ ...newest, live: true }, ...older];
  const title = edited || !commit ? 'Now, not committed' : commit.title;
  return [{ id: 'now', title, at: commit?.at, files: edited ? undefined : commit?.files, live: true }, ...stops];
}

/**
 * Give a mark its height.
 *
 * Parameters
 * ----------
 * lines : number|undefined
 *     How many lines the commit changed.
 *
 * Returns
 * -------
 * number
 *     The height in pixels, from 6 for none to 32. Ten times the lines is about 7 pixels more.
 */
export const markHeight = lines => Math.round(Math.min(32, 6 + 7 * Math.log10(1 + (lines ?? 0))));

/**
 * Write when a commit was made.
 *
 * Parameters
 * ----------
 * at : number
 *     The time, in seconds since 1970.
 * o : Object, optional
 *     Other parts than the day and the month, as `Intl.DateTimeFormat` takes them.
 *
 * Returns
 * -------
 * string
 *     Such as `21 November`, with the year when it isn't this one.
 */
export function dayOf(at, o = {}) {
  const date = new Date(at * 1000),
    year = date.getFullYear() === new Date().getFullYear() ? undefined : 'numeric';
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year, ...o }).format(date);
}

/**
 * Write counts of findings.
 *
 * Parameters
 * ----------
 * counts : Object|undefined
 *     How many there are of each severity.
 *
 * Returns
 * -------
 * string
 *     Such as `1 high, 2 medium`, or nothing.
 */
const listed = counts =>
  Object.entries(WORDS)
    .filter(([s]) => counts?.[s])
    .map(([s, word]) => `${counts[s]} ${word}`)
    .join(', ');

/**
 * Write what a mark stands for.
 *
 * Parameters
 * ----------
 * mark : Object
 *     From `marksOf`.
 *
 * Returns
 * -------
 * string
 *     The commit's title, its day, its size, and the findings that came and went with it.
 */
export function markText(mark) {
  const came = listed(mark.came),
    went = listed(mark.went);
  return [
    mark.title,
    mark.at && dayOf(mark.at, { hour: '2-digit', minute: '2-digit' }),
    mark.files === 0 ? 'no code changed' : mark.files && `${mark.files} file${mark.files > 1 ? 's' : ''}`,
    came && `new findings: ${came}`,
    went && `closed findings: ${went}`,
  ]
    .filter(Boolean)
    .join(' · ');
}

/**
 * Choose the marks that get their day written below.
 *
 * Parameters
 * ----------
 * marks : Array<Object>
 *     From `marksOf`.
 * apart : number
 *     How many marks have to be between two days, for their words to fit.
 *
 * Returns
 * -------
 * Map<number, string>
 *     The day, such as `Fri 5 Dec`, by the mark's place in the list. It stands at the first commit of that day.
 */
export function markDays(marks, apart) {
  const days = new Map();
  let last = Infinity;
  for (let i = marks.length - 1; i >= 0; i--) {
    if (!marks[i].at) continue;
    const day = dayOf(marks[i].at),
      isFirst = !marks[i + 1]?.at || dayOf(marks[i + 1].at) !== day;
    if (!isFirst || last - i < apart || i < apart / 2) continue;
    const short = dayOf(marks[i].at, { month: 'short' });
    // With a year there is no room for the day of the week.
    days.set(i, /\d{4}/.test(short) ? short : dayOf(marks[i].at, { weekday: 'short', month: 'short' }).replace(',', ''));
    last = i;
  }
  return days;
}

/**
 * Follow a picture to another commit, where its file or function may have another name.
 *
 * Parameters
 * ----------
 * marks : Array<Object>
 *     From `marksOf`.
 * id : string
 *     The picture's id.
 * from : number
 *     The place in the list of the commit it is on.
 * to : number
 *     The place of the other one.
 *
 * Returns
 * -------
 * string
 *     Its id there. It may not be on that map at all.
 */
export function follow(marks, id, from, to) {
  for (let i = from; i < to; i++) id = marks[i].moved?.[id] ?? id;
  for (let i = from - 1; i >= to; i--) id = Object.keys(marks[i].moved ?? {}).find(newer => marks[i].moved[newer] === id) ?? id;
  return id;
}

/**
 * Get what the pictures of one commit were called on an older one.
 *
 * Parameters
 * ----------
 * marks : Array<Object>
 *     From `marksOf`.
 * from : number
 *     The place in the list of the commit.
 * to : number
 *     The place of the older one.
 *
 * Returns
 * -------
 * function(string): string
 *     Takes a picture's id, and gives the one it had. That is the same id for most.
 */
export function namesBefore(marks, from, to) {
  const moved = marks.slice(from, to).flatMap(mark => Object.keys(mark.moved ?? {})),
    was = new Map(moved.map(id => [id, follow(marks, id, from, to)]));
  return id => was.get(id) ?? id;
}

/**
 * Choose the commits between two that changed the most.
 *
 * Parameters
 * ----------
 * marks : Array<Object>
 *     From `marksOf`.
 * from : number
 *     The place in the list of the newer one, which counts too when it is a commit.
 * to : number
 *     The place of the older one, which doesn't count.
 * most : number
 *     How many to choose.
 *
 * Returns
 * -------
 * Array<number>
 *     Their places, the newest first. A commit that changed no code is left out.
 */
export function largest(marks, from, to, most) {
  const places = [];
  for (let i = from; i < to; i++) if (marks[i].id !== 'now' && marks[i].lines) places.push(i);
  return places
    .sort((a, b) => marks[b].lines - marks[a].lines)
    .slice(0, most)
    .sort((a, b) => a - b);
}
