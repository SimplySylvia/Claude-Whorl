// Starts the viewer. Each file declares its functions when it loads and wires up its part of the page in init(). The order
// is the v4.28 demo's: a later file may use what an earlier one set up, and handlers on the same event run in it too.
import { init as icons } from './icons.js';
import { init as theme } from './theme.js';
import { init as state } from './state.js';
import { init as shell } from './shell.js';
import { init as inspector } from './inspector.js';
import { init as views } from './views.js';
import { init as actions } from './actions.js';

// Chips and labels are drawn to fit their text, so the type has to be in before the first drawing.
Promise.all(['600 17px Urbanist', '500 12px "Atkinson Hyperlegible Mono"'].map(font => document.fonts.load(font))).then(
  () => {
    icons();
    theme();
    state();
    shell();
    inspector();
    views();
    actions();
  },
);
