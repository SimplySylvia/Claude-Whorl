"""Read what a Python part of a repo is built with, from the files that list its packages."""

import posixpath
import re
import tomllib

LISTS = re.compile(r"pyproject\.toml|Pipfile|requirements([.-][\w.-]+)?\.txt")
"""The files that list packages."""

FRAMEWORKS = [
    ("django", "Django", "gate"), ("fastapi", "FastAPI", "gate"), ("flask", "Flask", "gate"), ("flask-appbuilder", "Flask", "gate"),
    ("quart", "Quart", "gate"), ("litestar", "Litestar", "gate"), ("starlette", "Starlette", "gate"), ("sanic", "Sanic", "gate"),
    ("streamlit", "Streamlit", "browser"), ("celery", "Celery", "cog"), ("dramatiq", "Dramatiq", "cog"),
]  # fmt: skip
"""What a Python app is built on, as `apps.FRAMEWORKS` has it."""

TOOLS = [
    ("djangorestframework", "Django REST framework"), ("sqlalchemy", "SQLAlchemy"), ("sqlmodel", "SQLModel"), ("celery", "Celery"),
    ("dramatiq", "Dramatiq"), ("pydantic", "Pydantic"), ("alembic", "Alembic"), ("graphene-django", "Graphene"), ("pandas", "pandas"),
]  # fmt: skip
"""What else is worth telling."""

DRIVERS = [
    ("PostgreSQL", {"psycopg", "psycopg2", "psycopg2-binary", "asyncpg", "pg8000"}),
    ("MySQL", {"mysqlclient", "pymysql", "aiomysql", "asyncmy", "mysql-connector-python"}),
    ("SQLite", {"aiosqlite"}),
]
"""The packages that say which database is behind SQLAlchemy or Django."""

ASKED = re.compile(r"\s*([A-Za-z0-9][\w.-]*)\s*(?:\[[^\]]*\])?\s*(?:[=~><!]=?=?\s*v?(\d+))?")
"""One package in a list, with the main version when it states one."""


class Part:
    """
    A folder with a list of Python packages.

    Parameters
    ----------
    folder : str
        The folder.

    Attributes
    ----------
    name : str
        What it is called there. Empty when nothing says so.
    needs : dict of str to str
        The main version of each package it needs, by name. Nothing where none is stated.
    lists : list of str
        The names of the files.
    """

    def __init__(self, folder):
        self.folder, self.name, self.needs, self.lists = folder, "", {}, []

    def read(self, name, text):
        """
        Read one of its lists.

        Parameters
        ----------
        name : str
            The file's name.
        text : str
            What it holds. A list that isn't right adds nothing.
        """
        self.lists.append(name)
        if name.endswith(".txt"):
            asked = [line for line in text.splitlines() if not line.lstrip().startswith(("#", "-", "git+", "http"))]
        else:
            try:
                said = tomllib.loads(text)
            except tomllib.TOMLDecodeError:
                return
            project, poetry = (part if isinstance(part, dict) else {} for part in (said.get("project"), said.get("tool", {}).get("poetry")))
            self.name = str(project.get("name") or poetry.get("name") or self.name)
            asked = project.get("dependencies") if isinstance(project.get("dependencies"), list) else []
            for listed in (poetry.get("dependencies"), said.get("packages")):
                for package, version in listed.items() if isinstance(listed, dict) else ():
                    asked.append(f"{package}=={re.sub(r'^[^0-9]*', '', version)}" if isinstance(version, str) else package)
        for line in asked:
            if isinstance(line, str) and (found := ASKED.match(line)):
                version = found[2] or ""  # "0" says nothing about which one it is
                self.needs[re.sub(r"[-_.]+", "-", found[1]).lower()] = "" if version == "0" else version

    @property
    def framework(self):
        """
        Say what it is built on.

        Returns
        -------
        tuple of (str, str) or None
            The name and the pictogram. None when it needs no framework that Whorl knows.
        """
        return next(((label, icon) for package, label, icon in FRAMEWORKS if package in self.needs), None)

    @property
    def stack(self):
        """
        List what it is built with.

        Returns
        -------
        list of str
            Each with its main version, the framework first.
        """
        told = {label: self.needs[package] for package, label, *_ in (*FRAMEWORKS, *TOOLS) if package in self.needs}
        return [f"{label} {version}".strip() for label, version in told.items()]


def python_parts(texts):
    """
    Find the folders of a repo that list Python packages.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to Part
        By folder.
    """
    found = {}
    for path in sorted(texts):
        folder, name = posixpath.split(path)
        if LISTS.fullmatch(name):
            found.setdefault(folder, Part(folder)).read(name, texts[path])
    return found


def driven_by(needs):
    """
    Name the database that some packages speak to.

    Parameters
    ----------
    needs : dict of str to str
        The packages.

    Returns
    -------
    str or None
        Its name.
    """
    return next((name for name, packages in DRIVERS if packages & set(needs)), None)
