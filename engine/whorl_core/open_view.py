"""`whorl open`: put the viewer and the map in .whorl/view/ and open it in the browser."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import validate

PLUGIN = Path(__file__).resolve().parent.parent.parent
VIEWER = PLUGIN / "viewer" / "dist" / "index.html"
SAMPLE = PLUGIN / "fixtures" / "shopfront"

# What Whorl writes for itself. The rest of .whorl/ is the team's, to commit (PRD.md, "Files in the user's repo").
IGNORED = "graph.db\ngraph.json\nfindings.json\nview/\nhistory/\ndiagrams/\ningest.log\n"

LAYERS = {"system": "L0", "flow": "L1", "function": "L2", "loop": "L3"}
MAX_MATCHES = 8


def find(target, graph, findings):
    """Ids the target names: an exact id, a layer, or else every box, picture and finding whose name contains it."""
    known = {g["id"] for g in graph["graphs"]} | {n["id"] for n in graph["nodes"]} | {f["id"] for f in findings["findings"]}
    if target in known:
        return [target]
    word = target.casefold()
    if word in LAYERS:
        return [g["id"] for g in graph["graphs"] if g["layer"] == LAYERS[word] and g["kind"] == word][:1]
    named = (
        [(g["id"], g["title"]) for g in graph["graphs"]]
        + [(n["id"], n["label"]) for n in graph["nodes"]]
        + [(f["id"], f"{f['rule']} {f['title']}") for f in findings["findings"]]
    )
    exact = [id for id, name in named if name.casefold() == word]
    return exact or [id for id, name in named if word in name.casefold()]


def write_view(folder, graph, findings, at=None):
    """Write the page and its map. Returns the page's path."""
    view = folder / "view"
    view.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text(IGNORED, encoding="utf-8")
    data = {"graph": graph, "findings": findings}
    if at:
        data["at"] = at
    # A script and not JSON: a page opened from disk may not fetch the files beside it.
    (view / "data.js").write_text(f"window.WHORL={json.dumps(data, separators=(',', ':'))};\n", encoding="utf-8")
    page = view / "index.html"
    shutil.copyfile(VIEWER, page)
    return page


def opener():
    """The command that opens a file in the browser here, or None."""
    if os.environ.get("WHORL_OPENER"):
        return [os.environ["WHORL_OPENER"]]
    if sys.platform == "darwin":
        return ["open"]
    if sys.platform == "win32":
        return ["cmd", "/c", "start", ""]
    has_screen = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    for name in ("wslview", "xdg-open"):
        if shutil.which(name) and (has_screen or name == "wslview"):
            return [name]
    return None


def launch(page):
    command = opener()
    if not command:
        return False
    try:
        return subprocess.run([*command, str(page)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run(args):
    folder = Path(args.folder)
    has_map = (folder / "graph.json").exists() and not args.sample
    graph, findings, checked = validate.load(folder if has_map else SAMPLE)
    for name, problems in checked:
        if problems:
            validate.report(name, problems)
            return 1

    at, target = None, " ".join(args.target).strip()
    if target:
        matches = find(target, graph, findings)
        if len(matches) != 1:
            print(f"whorl: {'nothing' if not matches else 'more than one thing'} on this map is called “{target}”.", file=sys.stderr)
            for match in matches[:MAX_MATCHES]:
                print(f"    {match}", file=sys.stderr)
            if len(matches) > MAX_MATCHES:
                print(f"    … {len(matches) - MAX_MATCHES} more", file=sys.stderr)
            return 1
        at = matches[0]

    page = write_view(folder, graph, findings, at).resolve()
    if not has_map:
        print("This repo has no map yet, so this is Whorl's sample app, Shopfront." if not args.sample else "Whorl's sample app, Shopfront.")
    opened = not args.no_browser and launch(page)
    print(f"{'Opened' if opened else 'Open this in a browser:'} {page}")
    print(f"  {validate.summary(graph, findings)}{f', starting at {at}' if at else ''}")
    return 0


def add_command(commands):
    parser = commands.add_parser("open", help="open the map in the browser")
    parser.add_argument("target", nargs="*", help="a box, picture, layer or finding to start at, by id or name")
    parser.add_argument("--folder", default=".whorl", help="where the map is (default: .whorl)")
    parser.add_argument("--sample", action="store_true", help="open Whorl's sample app instead of this repo's map")
    parser.add_argument("--no-browser", action="store_true", help="write the page and print its path")
    parser.set_defaults(run=run)
