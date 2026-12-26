"""``whorl platform``: list what a repo's files deploy it on, and which app each part runs."""

import sqlite3

from ..export.graph import app_name
from ..packages import PackagesMissing
from ..platform.match import can_run_app, place_apps
from ..platform.sorts import RUNS
from ..platform.facts import say
from ..platform.said import PLACE, BadOverrides, read_said, say_runs
from ..source.files import NotARepo, repo_root
from ..store.update import update
from ..system.apps import apps_beside
from ..system.draw import apps_in
from ..system.uses import settings_texts
from .report import count, tell

NOTHING = "nothing"
"""What a person writes for a part that runs nothing of the repo."""


def add_command(commands):
    """
    Declare ``whorl platform`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    about = "list what the app is deployed on, from its Terraform, Kubernetes, Cloud Run and Docker Compose files"
    parser = commands.add_parser("platform", help=about)
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.add_argument("--runs", nargs=2, metavar=("PART", "APP"), help=f"say which app's folder a part runs, or {NOTHING}")
    parser.set_defaults(run=run)


def run(args):
    """
    Bring the map up to date and print each part of the platform with its place in the files.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made or what a person says can't be right, else 0.
    """
    try:
        root = repo_root(args.folder)
        db = update(root, tell).db
        texts, apps, name = settings_texts(db), apps_in(db, app_name(root)), app_name(root)
        db.close()
        beside = apps_beside(texts, name, apps)
        placed = place_apps(texts, apps, name, read_said(root), beside)
        if args.runs:
            _say(root, placed, [*apps, *beside], *args.runs)
            return 0
    except (NotARepo, PackagesMissing, BadOverrides, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    for one in placed:
        _show(*one)
    if not placed:
        print("no files that deploy the app were found (Whorl reads Terraform, Kubernetes, Cloud Run and Docker Compose)")
    nowhere = [
        app.folder or "." for app in apps if not any(match.app == app.folder for one in placed for match in one.matches.values())
    ]
    if placed and nowhere:
        print(f"where does this run? {', '.join(nowhere)}")
    return 0


def _say(root, placed, apps, part, folder):
    """
    Keep what a person says about a part.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    placed : list of platform.match.Placed
        The platforms.
    apps : list of system.apps.App
        The apps.
    part : str
        The name of the part.
    folder : str
        The folder of an app, or `NOTHING`.

    Raises
    ------
    platform.said.BadOverrides
        When there is no such part or no such app.
    """
    names = sorted({one.name for each in placed for one in each.platform.parts})
    folders = [app.folder.strip("/") for app in apps]
    folder = folder.removeprefix("./").strip("/") if folder != "." else ""
    if part not in names:
        raise BadOverrides(f"there is no part called {part}. whorl platform lists them")
    if folder != NOTHING and folder not in folders:
        raise BadOverrides(
            f"there is no app in {folder or 'the top folder'}. The apps are {', '.join(one or '.' for one in folders)}"
        )
    say_runs(root, part, None if folder == NOTHING else folder)
    print(f"{part} runs {folder or '.' if folder != NOTHING else 'nothing of this repo'}.")
    print(f"Kept in {PLACE}. Commit it, so the whole team has it.")


def _show(platform, matches):
    """
    Print one platform.

    Parameters
    ----------
    platform : platform.find.Platform
        The platform.
    matches : dict of str to platform.match.Match
        The app that each part runs, by the part's address.
    """
    print(f"{platform.folder or '(top of the repo)'} ({platform.by})")
    if platform.also:
        print(f"  the same again in {', '.join(platform.also)}")
    names = {part.address: part.name for part in platform.parts}
    ways = {}
    for wire in platform.wires:
        ways.setdefault(wire.start, {}).setdefault(wire.how, []).append(names[wire.end])
    for part in platform.parts:
        print(f"  {part.sort:<9} {part.name} ({part.about}){'' if part.made else ', made elsewhere'}  {part.file}:{part.line}")
        if part.address in matches:
            match = matches[part.address]
            print(f"            is {match.app or 'the app'}{'' if match.read else ' (not on the map)'}: {match.how}")
        elif part.sort in RUNS and can_run_app(part):
            print("            what does this run?")
        for container in part.containers:
            if image := say(container.image):
                print(f"            runs {image}")
        for how, ends in ways.get(part.address, {}).items():
            print(f"            {'sends to' if how == 'sends' else how} {', '.join(ends)}")
    print(f"  {count(len(platform.parts), 'part')}, {count(len(platform.wires), 'wire')}")
