"""``whorl rules``: list the rules and how the repo sets them, or turn one on or off."""

from ..rules.registry import RULES
from ..rules.settings import PLACE, BadSettings, read_settings
from ..rules.switch import switch
from ..source.files import NotARepo, repo_root
from .report import SAID, tell


def add_command(commands):
    """
    Declare ``whorl rules`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("rules", help="list the rules, or turn one on or off")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.add_argument("--off", action="append", default=[], metavar="WH###", help="turn a rule off for everyone on the repo")
    parser.add_argument("--on", action="append", default=[], metavar="WH###", help="turn a rule on, at its own level")
    parser.set_defaults(run=run)


def run(args):
    """
    Change what was asked, then list every rule.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the settings can't be read or changed, else 0.
    """
    try:
        root = repo_root(args.folder)
        for word, rules in (("off", args.off), ("on", args.on)):
            for rule in rules:
                switch(root, rule, word)
        wanted = read_settings(root)
    except (NotARepo, BadSettings, OSError) as e:
        tell(e)
        return 1
    for rule in RULES:
        choice = wanted[rule.id]
        skips = f"  (not in {', '.join(choice.skip)})" if choice.on and choice.skip else ""
        print(f"{rule.id}  {SAID[choice.base] if choice.on else 'Off':<6}  {rule.title}{skips}")
    print(f"\nSet in {PLACE}. Commit it, so the whole team gets the same.")
    return 0
