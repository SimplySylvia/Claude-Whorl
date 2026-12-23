# input: what a person does

Turns clicks, keys, wheels and fingers into calls to the other folders. Nothing is drawn here.

| File | What it holds |
| --- | --- |
| [`clicks.js`](clicks.js) | Every click on something with a `data-` name, anywhere on the page. |
| [`chips.js`](chips.js) | Clicks on the chips around the boxes. |
| [`keyboard.js`](keyboard.js) | Every shortcut. `shell/shortcuts.js` lists them for the person. |
| [`pointer.js`](pointer.js) | The mouse, pen and fingers on the map. |
| [`wheel.js`](wheel.js) | The mouse wheel and the trackpad. |
| [`layer-steps.js`](layer-steps.js) | The two buttons that change layer. |
| [`history.js`](history.js) | The page's address, and the browser's back and forward buttons. |

A button says what it does in a `data-` attribute, such as `data-go="lp-charge"`. `clicks.js` holds the one listener for the whole
page and looks that name up, so HTML can be drawn again without attaching anything to it.
