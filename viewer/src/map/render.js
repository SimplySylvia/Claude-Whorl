/** Draw the current picture. Everything on the map is drawn again from `S` each time. */

import { $ } from '../core/dom.js';
import { S } from '../core/state.js';
import { kids } from '../model/graph.js';
import { boxes } from './boxes.js';
import { applyView } from './camera.js';
import { drawEffects } from './effects.js';
import { heatLayer } from './heat.js';
import { overlay } from './overlay.js';
import { collapsedGroups, layerFrame, loopOutlines, moduleRegions, openGroups } from './regions.js';
import { readScene } from './scene.js';
import { world } from './surface.js';
import { keepPhase, playChanges, playIntro } from './transitions.js';
import { wires } from './wires.js';

/** Draw the current picture into the page. */
export function render() {
  playChanges();
  keepPhase();
  const scene = readScene(),
    { gr } = scene;
  drawLayerSteps(gr);
  playIntro();
  // Later parts cover earlier ones.
  world.innerHTML = [
    layerFrame(scene),
    openGroups(scene),
    moduleRegions(scene),
    loopOutlines(scene),
    S.heat ? heatLayer(gr, scene.hidden, scene.frames.filter(scene.isCollapsed)) : '',
    wires(scene),
    boxes(scene),
    collapsedGroups(scene),
    overlay(gr),
  ].join('');
  if (!gr.nodes.some(n => n.id === S.focus)) S.focus = gr.nodes[0].id;
  world.querySelector(`.n[data-id="${CSS.escape(S.focus)}"]`)?.setAttribute('tabindex', '0');
  applyView();
  drawEffects();
}

/**
 * Update the layer number and its up and down buttons.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The current picture.
 */
function drawLayerSteps(gr) {
  $('lvTxt').textContent = `${gr.layer != null ? gr.layer + 1 : S.trail.length}/4`;
  $('bLUp').disabled = S.trail.length < 2;
  $('bLDn').disabled = !gr.nodes.some(n => kids(n).length);
}
