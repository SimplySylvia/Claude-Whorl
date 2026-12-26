/** A play-through made from the code alone: a request walked through its flow, when nothing measured it. */

/** What the id of such a play-through starts with. The rest is the flow's. */
export const FROM_CODE = 'code:';

/** How many flows it goes through: a request, the job it hands out, and what that hands out. */
const MOST_FLOWS = 3;

/**
 * Walk through a flow, from where the work comes in to the reply.
 *
 * Parameters
 * ----------
 * G : Object
 *     The pictures, by id.
 * gid : string
 *     The flow's id.
 *
 * Returns
 * -------
 * Object|null
 *     A play-through as `PLAY` has it, whose steps have no time. Null for a picture that isn't a flow, and for a flow with one box.
 */
export function walkCode(G, gid) {
  const steps = [], waiting = [gid], been = new Set(waiting);
  for (const flow of waiting) {
    for (const step of stepsOf(G[flow], flow, steps.length > 0)) {
      steps.push(step);
      const box = G[flow].nodes.find(n => n.id === step.n);
      if (box.kind === 'flow' && G[box.child] && !been.has(box.child) && waiting.length < MOST_FLOWS) {
        been.add(box.child);
        waiting.push(box.child);
      }
    }
  }
  if (steps.length < 2) return null;
  return { title: G[gid].title, src: 'From the code alone, with no times. A branch may skip some of these steps.', steps };
}

/**
 * Write the steps of one flow.
 *
 * Parameters
 * ----------
 * picture : Object
 *     Its picture.
 * gid : string
 *     The picture's id.
 * later : boolean
 *     Whether another flow handed this one its work.
 *
 * Returns
 * -------
 * Array<Object>
 *     The steps as `PLAY` has them. None when nothing comes in there.
 */
function stepsOf(picture, gid, later) {
  const start = picture.nodes.find(n => n.kind === 'entry');
  if (!start) return [];
  const steps = [{ g: gid, n: start.id, txt: later ? `Later, ${start.label} picks it up.` : `${start.label} comes in.` }];
  const way = longestWay(picture, start.id);
  way.forEach((id, i) => {
    if (i) steps.push({ g: gid, n: id, from: way[i - 1], txt: textOf(picture.nodes.find(n => n.id === id)) });
    for (const wire of picture.edges.filter(e => e.f === id && e.k === 'emits' && !way.includes(e.t))) {
      steps.push({ g: gid, n: wire.t, from: id, txt: `It hands work to ${picture.nodes.find(n => n.id === wire.t).label}, and goes on.` });
    }
  });
  return steps;
}

/**
 * Find the way through a flow that shows the most of it. One that ends with the reply comes before one that ends with an error.
 *
 * Parameters
 * ----------
 * picture : Object
 *     The flow's picture.
 * start : string
 *     The box to start from.
 *
 * Returns
 * -------
 * Array<string>
 *     The ids of the boxes. A wire that goes back is not followed.
 */
function longestWay(picture, start) {
  const found = new Map(),
    worth = way => way.length + (picture.nodes.find(n => n.id === way.at(-1)).label === 'Reply' ? picture.nodes.length : 0);
  const from = id => {
    if (found.has(id)) return found.get(id);
    found.set(id, [id]); // a circle ends here
    let best = [];
    for (const { f, t, k } of picture.edges) {
      if (f !== id || k) continue;
      const way = from(t);
      if (!best.length || worth(way) > worth(best)) best = way;
    }
    found.set(id, [id, ...best.filter(one => one !== id)]);
    return found.get(id);
  };
  return from(start);
}

/**
 * Say what happens at a box.
 *
 * Parameters
 * ----------
 * box : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     A sentence.
 */
function textOf(box) {
  if (box.kind === 'loop') return `It goes round: ${box.label}.`;
  if (box.kind === 'exit') return box.label === 'Reply' ? 'The reply goes out.' : `It ends: ${box.label}.`;
  return `${box.label}${box.sub ? ` · ${box.sub}` : ''}`;
}
