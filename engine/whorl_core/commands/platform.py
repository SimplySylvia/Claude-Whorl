"""``whorl platform``: list what a repo's files deploy it on."""

import sqlite3

from ..packages import PackagesMissing
from ..platform.find import platforms
from ..platform.parts import say
from ..source.files import NotARepo, repo_root
from ..store.update import update
from ..system.uses import settings_texts
from .report import count, tell


def add_command(commands):
    """
    Declare ``whorl platform`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser(
        "platform", help="list what the app is deployed on, from its Terraform, Kubernetes, Cloud Run and Docker Compose files"
    )
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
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
        1 when the map can't be made, else 0.
    """
    try:
        db = update(repo_root(args.folder), tell).db
        found = platforms(settings_texts(db))
        db.close()
    except (NotARepo, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    for platform in found:
        _show(platform)
    if not found:
        print("no files that deploy the app were found (Whorl reads Terraform, Kubernetes, Cloud Run and Docker Compose)")
    return 0


def _show(platform):
    """
    Print one platform.

    Parameters
    ----------
    platform : platform.find.Platform
        The platform.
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
        for container in part.containers:
            if image := say(container.image):
                print(f"            runs {image}")
            if container.built:
                print(f"            built from {container.built}")
        for how, ends in ways.get(part.address, {}).items():
            print(f"            {'sends to' if how == 'sends' else how} {', '.join(ends)}")
    print(f"  {count(len(platform.parts), 'part')}, {count(len(platform.wires), 'wire')}")
