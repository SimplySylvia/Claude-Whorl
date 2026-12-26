# core: what every part uses

Small helpers and the page's state. Nothing here imports from another folder, so anything can import from here.

| File | What it holds |
| --- | --- |
| [`state.js`](state.js) | What the page is showing now. Every part of the viewer reads it, and draws again after changing it. |
| [`dom.js`](dom.js) | Small helpers for the page itself. It imports nothing: files that need these while they load must find them ready. |
| [`messages.js`](messages.js) | Telling the person something: out loud, in a passing message, in a dialog, or by filling the clipboard. |
| [`script.js`](script.js) | Run the scripts that sit beside the page. A page opened from disk may read nothing else. |
| [`format.js`](format.js) | How numbers from production are written. |
| [`theme.js`](theme.js) | Dark by default, with a choice of light or whatever the system uses. The choice is kept in this browser. |

## The state, `S`

There is one object, `S`, and no copies of it. The page changes in two steps: something sets fields on `S`, then calls the
function that draws them.

| After changing | Call | It draws |
| --- | --- | --- |
| what is on the map | `render()` in `map/render.js` | the map |
| what is chosen | `refresh()` in `shell/header.js` | the panels, the header and the tabs |
| which panels are open | `layout()` in `shell/frame.js` | the frame, and the space it leaves for the map |

`state.js` says what each field is.
