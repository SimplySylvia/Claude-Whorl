"""Take what a person typed or sent out of the words a span carries, so that only the app's own words are kept."""

import re

SQL = re.compile(
    r"""
    (?P<comment> --[^\n]* | /\*.*?(\*/|$) | \#[^\n>-][^\n]* )
    | (?P<text> [eEbBxXnN]?'(?:[^']|'')*'? | \$(?P<tag>\w*)\$.*?(?:\$(?P=tag)\$|$) )
    | (?P<quoted> "(?:[^"]|"")*"? | `[^`]*`? | \[[A-Za-z_]\w*\] )
    | (?P<hole> \$\d+ | :\w+ | @\w+ | %\(\w+\)s | %s | \? )
    | (?P<cast> :: )
    | (?P<number> (?<![\w.])[-+]?(?:0[xX][0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?) )
    | (?P<space> \s+ )
    """,
    re.VERBOSE | re.DOTALL,
)
"""The parts of a query that aren't its own words."""

NAME = re.compile(r'"[A-Za-z_][\w$. -]*"|`[A-Za-z_][\w$. -]*`|\[\w+\]')
"""A quoted name of a table or a column."""

NAMES_IN_QUOTES = ("postgresql", "sqlite", "oracle.db", "cockroachdb", "redshift", "snowflake", "trino", "microsoft.sql_server")
"""The databases where double quotes can only stand around a name. Elsewhere they may stand around a value."""

LISTS = re.compile(r"\((\s*\?\s*,)+\s*\?\s*\)")
"""A list of values."""

ROWS = re.compile(r"(\(\?\)\s*,\s*)+\(\?\)")
"""Several rows of them."""

LONGEST = 2000
"""How much of a query is kept, in characters."""

TABLE = re.compile(r"\b(?:FROM|INTO|UPDATE|TABLE|JOIN)\s+(?:ONLY\s+)?([\w$.\"`\[\]]+)", re.IGNORECASE)
"""The first table a query names."""

VALUES = re.compile(
    r"""
    '[^']*'? | "[^"]*"?                                   # what is in quotes
    | \S*://\S* | \S*@\S*                                  # addresses
    | (?<!\S)\S*/\S*                                       # paths
    | \b[0-9a-fA-F]{8}[0-9a-fA-F-]*\b                      # ids
    | \w*\d{3,}\w* | (?<![\w.])\d+(?![\w.])                # numbers
    """,
    re.VERBOSE,
)
"""What in a span's name may be a value and not a word."""


def clean_query(text, system):
    """
    Take the values out of a query.

    Parameters
    ----------
    text : str
        The query, as it was sent.
    system : str
        The database, as OpenTelemetry names it.

    Returns
    -------
    str
        The query with ``?`` for each value, on one line and without comments.

    Notes
    -----
    Databases don't agree on whether a backslash in front of a quote ends the text. A wrong guess would swap what is a value and what
    isn't, so a query with a backslash is kept only up to its first quote.
    """
    if "\\" in text:
        text = re.split(r"['\"`$\\]", text, maxsplit=1)[0] + " …"

    def put(match):
        """
        Choose what stands in for one part.

        Parameters
        ----------
        match : re.Match
            The part.

        Returns
        -------
        str
            The part itself when it is a name, a space or a question mark.
        """
        kind, part = match.lastgroup, match[0]
        if match["tag"] is not None:
            kind = "text"
        if kind == "quoted":
            is_name = NAME.fullmatch(part) and (part[0] != '"' or system in NAMES_IN_QUOTES)
            return part if is_name else "?"
        return {"comment": " ", "space": " ", "cast": part}.get(kind, "?")

    plain = " ".join(SQL.sub(put, text).split())
    return ROWS.sub("(?)", LISTS.sub("(?)", plain))[:LONGEST]


def name_query(text):
    """
    Say what a query does in two words.

    Parameters
    ----------
    text : str
        The query, from `clean_query`.

    Returns
    -------
    str
        Such as ``SELECT orders``. Only the first word when it names no table.
    """
    first, table = re.match(r"\w*", text)[0].upper(), TABLE.search(text)
    return f"{first} {re.sub(r'[^A-Za-z0-9_$.]', '', table[1])}" if table else first


def clean_name(name):
    """
    Take the values out of a span's name.

    Parameters
    ----------
    name : str
        The name. It should be the same for each time the same thing is done, but nothing makes an app keep to that.

    Returns
    -------
    str
        The name with ``?`` for each part that may be a value.
    """
    return " ".join(VALUES.sub("?", name).split())[:120]
