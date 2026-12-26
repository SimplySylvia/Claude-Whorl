"""Cut an example that needs several files into those files."""

import re

PART = re.compile(r"^// file: (.+)\n", re.M)
"""The line that starts another file."""

MANY = re.compile(r"(.*?)(\d+)(\.\w+) to .*?(\d+)\.\w+$")
"""Several files that hold the same: ``page1.ts to page16.ts``."""


def parts(name, code):
    """
    Cut an example into files.

    Parameters
    ----------
    name : str
        The path of its first file, such as ``fire.ts``.
    code : str
        The example. ``// file: cart.ts`` starts another file, in a folder named after the first: ``fire/cart.ts``.
        ``// file: page1.ts to page16.ts`` starts 16 files that hold the same.

    Returns
    -------
    dict of str to str
        What each file holds, by path.
    """
    first, *others = PART.split(code)
    folder = name.rpartition(".")[0]
    files = {name: first}
    for path, rest in zip(others[::2], others[1::2], strict=True):
        many = MANY.match(path)
        paths = [f"{many[1]}{number}{many[3]}" for number in range(int(many[2]), int(many[4]) + 1)] if many else [path]
        files.update({f"{folder}/{one}": rest for one in paths})
    return files
