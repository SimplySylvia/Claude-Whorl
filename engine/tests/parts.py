"""Cut an example that needs several files into those files."""

import re

PART = re.compile(r"^// file: (\S+)\n", re.M)
"""The line that starts another file."""


def parts(name, code):
    """
    Cut an example into files.

    Parameters
    ----------
    name : str
        The path of its first file, such as ``fire.ts``.
    code : str
        The example. ``// file: cart.ts`` starts another file, in a folder named after the first: ``fire/cart.ts``.

    Returns
    -------
    dict of str to str
        What each file holds, by path.
    """
    first, *others = PART.split(code)
    folder = name.rpartition(".")[0]
    return {name: first, **{f"{folder}/{path}": rest for path, rest in zip(others[::2], others[1::2], strict=True)}}
