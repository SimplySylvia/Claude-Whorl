/** Start the viewer: once the fonts are here, run every step below in order. */

import { exposeForTests, offerTour, openFirstPicture } from './boot.js';
import { initShortcutLabels } from './core/dom.js';
import { initDialog } from './core/messages.js';
import { initTheme } from './core/theme.js';
import { initChipClicks } from './input/chips.js';
import { initClicks } from './input/clicks.js';
import { initHistory } from './input/history.js';
import { initKeyboard, initMapKeys } from './input/keyboard.js';
import { initLayerSteps } from './input/layer-steps.js';
import { initLongPressGuard, initPointer } from './input/pointer.js';
import { initWheel } from './input/wheel.js';
import { indexModel } from './model/findings.js';
import { initFindingForms } from './panels/finding-actions.js';
import { initOutline } from './panels/outline.js';
import { initCanvas, initCanvasShortcut } from './shell/canvas.js';
import { initFrame } from './shell/frame.js';
import { initIcons } from './shell/icons.js';
import { initInspector } from './shell/inspector.js';
import { initMenus, initSystemMenu } from './shell/menus.js';
import { initMinimap } from './shell/minimap.js';
import { initPalette, initPaletteFrame } from './shell/palette.js';
import { initSelectionBar } from './shell/selection-bar.js';
import { initSheet, initSheetSwipe } from './shell/sheet.js';
import { initInspectorFade, initTabPill } from './shell/tab-pill.js';
import { initLegendToggle, initLenses, initShellClicks, initToolbar, initZoomButtons } from './shell/toolbar.js';
import { initTimeline } from './shell/timeline.js';
import { initTooltip } from './shell/tooltip.js';
import { initWireMenu } from './shell/wire-menu.js';
import { initFollow } from './views/follow.js';
import { initModes } from './views/modes.js';
import { initPlayer } from './views/play.js';

/** What has to happen, in order. A step can count on everything above it. */
const STEPS = [
  initIcons,
  initTheme,
  () => indexModel(),
  initFrame,
  initSheet,
  initSelectionBar,
  initMenus,
  initPaletteFrame,
  initShellClicks,
  initToolbar,
  initHistory,
  initInspector,
  initModes,
  initFollow,
  initPlayer,
  initSystemMenu,

  initChipClicks,
  initClicks,
  initFindingForms,
  initOutline,
  initLenses,
  initDialog,
  initPalette,
  initKeyboard,
  initLongPressGuard,
  initPointer,
  initLayerSteps,
  initSheetSwipe,
  initLegendToggle,
  initWheel,
  initMapKeys,
  initZoomButtons,
  openFirstPicture,
  exposeForTests,
  offerTour,
  initCanvas,
  initTooltip,
  initWireMenu,
  initCanvasShortcut,
  initMinimap,
  initShortcutLabels,
  initTabPill,
  initTimeline,
  initInspectorFade,
];

/** The fonts that text is measured in. Layout needs them before it can place a box. */
const FONTS = ['600 17px Urbanist', '500 12px "Atkinson Hyperlegible Mono"'];
Promise.all(FONTS.map(font => document.fonts.load(font))).then(() => STEPS.forEach(step => step()));
