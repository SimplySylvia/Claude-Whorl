import { exposeForTests, offerTour, openFirstPicture } from './boot.js';
import { initShortcutLabels } from './core/dom.js';
import { initDialog } from './core/messages.js';
import { initTheme } from './core/theme.js';
import { initChipClicks } from './input/chips.js';
import { initClicks, initViewClicks } from './input/clicks.js';
import { initHistory } from './input/history.js';
import { initKeyboard, initMapKeys } from './input/keyboard.js';
import { initLayerSteps } from './input/layer-steps.js';
import { initLongPressGuard, initPointer } from './input/pointer.js';
import { initWheel } from './input/wheel.js';
import { initModel } from './model/findings.js';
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
import { initTooltip } from './shell/tooltip.js';
import { initWireMenu } from './shell/wire-menu.js';
import { initModes } from './views/modes.js';
import { initPlayer } from './views/play.js';

const STEPS = [
  initIcons,
  initTheme,
  initModel,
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
  initPlayer,
  initSystemMenu,
  initViewClicks,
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
  initInspectorFade,
];

const FONTS = ['600 17px Urbanist', '500 12px "Atkinson Hyperlegible Mono"'];
Promise.all(FONTS.map(font => document.fonts.load(font))).then(() => STEPS.forEach(step => step()));
