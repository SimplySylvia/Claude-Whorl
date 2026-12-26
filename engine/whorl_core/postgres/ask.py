"""Ask a PostgreSQL server about its tables and queries, through ``psql`` and without changing anything."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

LONGEST = 120
"""How many seconds the server gets to answer."""

PARTS = {"hostname": "PGHOST", "username": "PGUSER", "password": "PGPASSWORD"}
"""The parts of an address, and the variable that tells psql each."""

OPTIONS = {
    "host": "PGHOST", "port": "PGPORT", "user": "PGUSER", "password": "PGPASSWORD", "dbname": "PGDATABASE", "sslmode": "PGSSLMODE",
    "sslrootcert": "PGSSLROOTCERT", "sslcert": "PGSSLCERT", "sslkey": "PGSSLKEY", "options": "PGOPTIONS", "service": "PGSERVICE",
    "channel_binding": "PGCHANNELBINDING", "target_session_attrs": "PGTARGETSESSIONATTRS",
}  # fmt: skip
"""The same for what can follow the ``?``. Others, such as Prisma's ``schema``, mean nothing to psql and are left out."""


class NoAnswer(Exception):
    """The server can't be asked, or it said no."""


def ask(address):
    """
    Ask everything that `ask.sql` asks.

    Parameters
    ----------
    address : str
        Where the server is, as ``postgresql://user:password@host/database``. Empty to leave that to psql's own variables, such as
        ``PGHOST`` and ``PGSERVICE``.

    Returns
    -------
    dict
        What the server said, with the queries as they were sent. Keep it only after `keep.cleaned`.

    Raises
    ------
    NoAnswer
        When there is no psql, or the server can't be reached or refuses.

    Notes
    -----
    The address goes to psql in its environment. As a part of the command, everyone on the computer could read the password.
    """
    psql = shutil.which("psql")
    if not psql:
        raise NoAnswer("psql isn't installed. It comes with PostgreSQL, and Whorl asks the server through it.")
    settings = {**os.environ, "PGCONNECT_TIMEOUT": "10", "PGAPPNAME": "whorl", "PGCLIENTENCODING": "UTF8", **_settings(address)}
    questions = (Path(__file__).parent / "ask.sql").read_text(encoding="utf-8")
    words = [psql, "--no-psqlrc", "--quiet", "--no-align", "--tuples-only", "--no-password", "--set=ON_ERROR_STOP=1"]
    try:
        said = subprocess.run(words, input=questions, env=settings, capture_output=True, encoding="utf-8", timeout=LONGEST)
    except subprocess.TimeoutExpired:
        raise NoAnswer(f"the server didn't answer within {LONGEST} seconds") from None
    if said.returncode:
        raise NoAnswer(said.stderr.strip() or f"psql ended with {said.returncode}")
    try:
        return json.loads(said.stdout)
    except ValueError:
        raise NoAnswer("the answer of the server can't be read") from None


def _settings(address):
    """
    Take an address apart for psql.

    Parameters
    ----------
    address : str
        The address, or empty.

    Returns
    -------
    dict of str to str
        The environment variables that say the same.

    Raises
    ------
    NoAnswer
        When it isn't the address of a PostgreSQL server. The message doesn't repeat it, since it can hold a password.
    """
    if not address:
        return {}
    try:
        url = urlsplit(address)
        port = url.port
    except ValueError:
        url = port = None
    if not url or url.scheme not in ("postgres", "postgresql"):
        raise NoAnswer("the address doesn't start with postgresql:// or can't be read")
    found = {name: unquote(value) for part, name in PARTS.items() if (value := getattr(url, part))}
    if port:
        found["PGPORT"] = str(port)
    if database := unquote(url.path.lstrip("/")):
        found["PGDATABASE"] = database
    return found | {OPTIONS[key]: value for key, value in parse_qsl(url.query) if key in OPTIONS}
