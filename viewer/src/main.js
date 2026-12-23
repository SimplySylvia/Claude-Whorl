// Starts the viewer. Each file declares its functions when it loads and wires up its part of the page in init(). The order
// is the v4.28 demo's: a later file may use what an earlier one set up, and handlers on the same event run in it too.
import { init as state } from './state.js';
import { init as shell } from './shell.js';
import { init as inspector } from './inspector.js';
import { init as views } from './views.js';
import { init as actions } from './actions.js';

state();
shell();
inspector();
views();
actions();
