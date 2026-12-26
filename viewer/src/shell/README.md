# shell: everything around the map

The frame of the page, and the bars, menus and dialogs that float over the map.

| File | What it holds |
| --- | --- |
| [`frame.js`](frame.js) | The frame of the page: which panels are open, how large, and what is left for the map. |
| [`header.js`](header.js) | Everything above the map, and the one function that brings all panels up to date. |
| [`tabs.js`](tabs.js) | The tabs of the panel on the right, which are the sheet's on a phone. |
| [`tab-pill.js`](tab-pill.js) | The pill behind the chosen tab, which slides from one to the next, and the panel's own small fade. |
| [`inspector.js`](inspector.js) | The width of the panel on the right. |
| [`sheet.js`](sheet.js) | The sheet that holds the panels on a phone. It stops at three heights: peek, half and full. |
| [`toolbar.js`](toolbar.js) | The buttons of the toolbar, the header and the menus. |
| [`timeline.js`](timeline.js) | The timeline: one mark for every commit, the newest on the right, and the words that say the page shows the past. |
| [`selection-bar.js`](selection-bar.js) | The small bar above the selected box. |
| [`menus.js`](menus.js) | The menus: the app's, the zoom's, the canvas's, a box's own, and the list of systems. |
| [`palette.js`](palette.js) | Search and commands. |
| [`zoom.js`](zoom.js) | Zooming by button, by shortcut and to a selection. |
| [`minimap.js`](minimap.js) | The small map in the corner. |
| [`legend.js`](legend.js) | The key to the map. |
| [`lens-keys.js`](lens-keys.js) | The keys to the two lenses, modules and heat. |
| [`wire-menu.js`](wire-menu.js) | The menu that hides kinds of wire. |
| [`canvas.js`](canvas.js) | The ground under the map: its pattern and its colour, kept in this browser. |
| [`tooltip.js`](tooltip.js) | The card that explains a mark on the map. |
| [`tour.js`](tour.js) | The tour for someone who is new here. |
| [`shortcuts.js`](shortcuts.js) | The list of shortcuts. `input/keyboard.js` is where they work. |
| [`icons.js`](icons.js) | The icons of buttons and menus: Lucide 1.88 (ISC License), the design system's set, drawn as strokes in the text's own colour. |
