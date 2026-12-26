"""``whorl facts``: print what whorl reads in one file, to see why the map shows what it does."""

import json

from ..facts import extract
from ..packages import PackagesMissing, ready
from ..rules.registry import looks_for
from ..source.files import language
from .report import tell


def add_command(commands):
    """
    Declare ``whorl facts`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("facts", help="print the facts in one TypeScript or Python file, as JSON")
    parser.add_argument("file", help="a .ts, .tsx or .py file")
    parser.set_defaults(run=run)


def run(args):
    """
    Read the file and print its facts.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the file can't be read, else 0.
    """
    kind = language(args.file)
    if kind is None:
        tell(f"{args.file} isn't a TypeScript or Python file with code in it")
        return 1
    try:
        with open(args.file, "rb") as file:
            code = file.read()
        ready(tell)
    except (OSError, PackagesMissing) as e:
        tell(e)
        return 1
    print(json.dumps(extract(code, kind, looks_for(kind)), indent=2, ensure_ascii=False))
    return 0
