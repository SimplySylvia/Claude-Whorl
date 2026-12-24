"""``whorl scan``: read a repo's code into facts and say what was found."""

import time

from ..packages import PackagesMissing
from ..source.files import NotARepo, repo_root
from ..source.scan import scan
from .report import count, tell


def add_command(commands):
    """
    Declare ``whorl scan`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("scan", help="read a repo's code and count what is in it")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Read the repo and print what it holds.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the folder isn't in a git repo or the code can't be read, else 0.
    """
    began = time.perf_counter()
    try:
        files = scan(repo_root(args.folder), tell)
    except (NotARepo, PackagesMissing) as e:
        tell(e)
        return 1
    functions = [facts for file in files.values() for name, facts in file["functions"].items() if name != "<file>"]
    loops = sum(len(facts["loops"]) for file in files.values() for facts in file["functions"].values())
    calls = sum(len(facts["calls"]) for file in files.values() for facts in file["functions"].values())
    print(", ".join([count(len(files), "file"), count(len(functions), "function"), count(calls, "call"), count(loops, "loop")]))
    broken = [path for path, file in files.items() if file["broken"]]
    if broken:
        print(f"  {count(len(broken), 'file')} with code whorl couldn't fully read, such as {broken[0]}")
    print(f"  {files.fresh} read, {len(files) - files.fresh} unchanged, in {time.perf_counter() - began:.1f} s")
    return 0
