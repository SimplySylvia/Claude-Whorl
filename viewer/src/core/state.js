/** What the page is showing now. Every part of the viewer reads it, and draws again after changing it. */

/**
 * The state of the page. Change a field, then call `render` for the map, `refresh` for the panels or `layout` for the
 * frame.
 *
 * Attributes
 * ----------
 * cur : string
 *     The picture on the map.
 * trail : Array<string>
 *     The pictures from the top down to it.
 * from : Object|null
 *     The box it was opened from, `{ g, n }`.
 * mode : string
 *     The view: `logic`, `runtime`, `data` or `states`.
 * _place : string|null
 *     The last picture on the logic map, to come back to.
 * selNode : string|null
 *     The selected box.
 * focus : string|null
 *     The box the keyboard is on.
 * hover : string|null
 *     The box under the pointer, on a picture with code.
 * charge : Object|null
 *     The box you are zooming into, `{ id, p }`, with how full its ring is.
 * upc : number
 *     How close a pinch is to going up a layer, from 0 to 1.
 * sel : string|null
 *     The chosen finding.
 * step : number|null
 *     The step of it that is lit.
 * drill : boolean
 *     Whether its details cover the list.
 * tab : string
 *     The tab above the list: `new`, `open`, `base`, `dis` or `fixed`.
 * fs : Object
 *     The list's filters: `sev`, `conf` and `inview`.
 * group : string
 *     How the list is grouped: `rule` or `place`.
 * ask : string|null
 *     The finding whose questions are open.
 * askA : number|null
 *     The question that was asked.
 * dis : string|null
 *     The finding whose dismiss form is open.
 * ov : boolean
 *     Whether marks show on code.
 * diff : boolean
 *     Whether the branch is compared with main.
 * only : boolean
 *     Whether boxes with no finding step back.
 * heat : boolean
 *     Whether the heat map is on.
 * mod : boolean
 *     Whether modules are coloured.
 * modF : string|null
 *     The one module to show alone.
 * wHide : Set<string>
 *     The kinds of wire that are hidden.
 * wOnlyF : boolean
 *     Whether only wires in findings show.
 * cmt : Object
 *     The groups a person opened or closed, by `picture#group`: true when closed.
 * far : boolean
 *     Whether boxes show large chips in place of details.
 * vfar : boolean
 *     Whether groups are closed by themselves.
 * play : Object|null
 *     The play-through: `k`, its id, `i`, the step, `on`, whether it runs, and `speed`.
 * tok : Object|null
 *     Where its token is, `{ x, y, err }`.
 * mobile : boolean
 *     Whether the page has the shape it takes on a phone.
 * bare : boolean
 *     Whether everything but the map is hidden.
 * lp : boolean
 *     Whether the panel on the left is open.
 * rp : boolean
 *     Whether the panel on the right is open.
 * rpw : number
 *     Its width in pixels.
 * rpUser : number|null
 *     The width a person gave it.
 * rpFull : boolean
 *     Whether it covers the whole page.
 * cons : boolean
 *     Whether the drawer at the bottom is open.
 * itab : string
 *     The open tab of the panel on the right.
 * snap : string
 *     How high the phone's sheet is: `peek`, `half` or `full`.
 * tool : string
 *     The pointer's tool: `select` or `hand`.
 * space : boolean
 *     Whether Space is down, which lends you the hand.
 * wheelZoom : boolean
 *     Whether a mouse wheel zooms.
 * bg : string
 *     The pattern of the ground.
 * bgc : string
 *     The colour of the ground.
 * stops : Array<Object>
 *     The newer maps this page has caught up with, newest first: `commit`, and what `compare` in `model/changes.js` found.
 * lit : boolean
 *     Whether the map shows what the newest of them changed, or the old commit it is of.
 * marks : Array<Object>
 *     What the timeline has a mark for, from `marksOf` in `model/timeline.js`. The first is the newest map.
 * past : Object|null
 *     The old commit the page shows, or null: `at`, its place in `marks`, `id`, its hash, `stop`, what it changed, in the form that
 *     `stops` has, and `isKnown`, whether that is known.
 * since : Object|null
 *     The older commit that the one on the page is compared with, or null: `id`, `at` and `stop` as in `past`, `files`, how many differ, and
 *     `then` and `now`, how many functions and findings the two have. `past` has those last two as well, for its commit and today.
 * address : Array<string>
 *     What the page's address named when it was opened, from `readAddress`.
 * tl : boolean
 *     Whether the timeline is open.
 * film : boolean
 *     Whether it goes on from commit to commit by itself.
 * following : boolean
 *     Whether the page looks for newer ones.
 * _hide : Set<string>
 *     The boxes the last drawing left out, inside closed groups.
 * _bl : Set<string>
 *     The boxes on this picture that the branch touches.
 * _mods : Object
 *     The modules on this picture, from `modulesOf`.
 * _mm : Object
 *     How the minimap was last drawn: its scale and its corner.
 * _mmv : Object
 *     Where the window on it is.
 *
 * Notes
 * -----
 * A name that begins with `_` is worked out while drawing and read by a later part of the same drawing. `initFrame`,
 * `initModes`, `initFollow`, `initCanvas` and `initWireMenu` add the fields their own files keep.
 */
export const S = {
  cur: 'system',
  trail: ['system'],
  from: null,
  sel: null,
  selNode: null,
  step: null,
  hover: null,
  diff: true,
  only: false,
  mod: false,
  tab: 'new',
  fs: { sev: null, conf: null, inview: false },
  group: 'rule',
  ask: null,
  askA: null,
  dis: null,
  charge: null,
  focus: null,
  ov: true,
};

/** Where each finding stands, by its id: open, dismissed, baselined or fixed. */
export const STATUS = {};
