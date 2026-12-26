"""Find the apps in a repo: the parts that are started or deployed by themselves."""

import json
import posixpath
import re
from typing import NamedTuple

from ..join.settings import parse_settings
from .python import python_parts

RUNNERS = re.compile(
    r"\b(next|nuxt|remix(-serve)?|react-router(-serve)?|astro|vite|vinxi|nest|node|bun|tsx|ts-node(-dev)?|nodemon|expo|wrangler|tauri"
    r"|electron\S*|react-scripts|ng serve|gatsby|svelte-kit|webpack(-dev-server| serve)|pm2|serverless|sst|next-remote-watch)\b"
)
"""Commands that start an app."""

BUILDS = re.compile(r"--watch\b|\bvite build\b|\bbuild\b.*-w\b|\bscripts/|\bstorybook\b")
"""Commands that keep building a package that others use."""

PASSED_ON = re.compile(
    r"\bturbo (run|dev|start)\b|--filter|\bworkspaces?\b|\s-w\s|\blerna\b|\bnx\b|\b(pnpm|yarn)( run)? -r\b|--prefix|--cwd"
)
"""Commands of a repo that start the apps in it, and not an app of its own."""

ASIDE = re.compile(
    r"(^|/)(\.[^/]+|tests?|[^/]*e2e[^/]*|__tests__|fixtures?|examples?|playgrounds?|samples?|templates?|scenarios|starters?|storybook"
    r"|benchmarks?|public)(/|$)"
)
"""Folders whose packages only help to build, test or explain the others."""

DEPLOYED = {
    "Dockerfile": "A container", "wrangler.toml": "Cloudflare Workers", "wrangler.json": "Cloudflare Workers",
    "wrangler.jsonc": "Cloudflare Workers", "vercel.json": "Vercel", "fly.toml": "Fly.io", "Procfile": "A Procfile",
    "serverless.yml": "Serverless Framework", "serverless.yaml": "Serverless Framework",
}  # fmt: skip
"""Files that say where a part runs."""

FRAMEWORKS = [
    ("next", "Next.js", "browser"), ("nuxt", "Nuxt", "browser"), ("@remix-run/react", "Remix", "browser"),
    ("@react-router/dev", "React Router", "browser"), ("@nestjs/core", "NestJS", "gate"), ("@angular/core", "Angular", "browser"),
    ("astro", "Astro", "browser"), ("expo", "Expo", "browser"), ("react-native", "React Native", "browser"),
    ("@tauri-apps/api", "Tauri", "browser"), ("electron", "Electron", "browser"), ("wrangler", "Cloudflare Workers", "gate"),
    ("hono", "Hono", "gate"), ("fastify", "Fastify", "gate"), ("express", "Express", "gate"), ("koa", "Koa", "gate"),
    ("svelte", "Svelte", "browser"), ("vue", "Vue", "browser"), ("preact", "Preact", "browser"), ("react", "React", "browser"),
]  # fmt: skip
"""What an app is built on: the package, its name, and the pictogram. The first that an app has is told."""

TOOLS = [
    ("typescript", "TypeScript"), ("@prisma/client", "Prisma"), ("drizzle-orm", "Drizzle"), ("typeorm", "TypeORM"),
    ("mongoose", "Mongoose"), ("@trpc/server", "tRPC"), ("graphql", "GraphQL"), ("bullmq", "BullMQ"), ("bull", "Bull"),
    ("inngest", "Inngest"), ("next-auth", "NextAuth"), ("better-auth", "Better Auth"), ("vite", "Vite"),
    ("@tanstack/react-query", "TanStack Query"), ("zod", "zod"),
    ("tailwindcss", "Tailwind CSS"),
]  # fmt: skip
"""What else is worth telling."""

MOST_TOLD = 7
"""How much of what an app is built with is told."""


class App(NamedTuple):
    """
    A part of the repo that is started or deployed by itself.

    Attributes
    ----------
    folder : str
        Its folder, with a ``/`` at the end. Empty for the repo's own.
    name : str
        What to call it.
    manifest : str
        The file that says it is one.
    framework : str
        What it is built on. Often empty for a plain worker.
    icon : str
        Its pictogram.
    stack : tuple of str
        What it is built with, each with its main version.
    runs_on : str
        Where it runs, as far as the repo says.
    needs : frozenset of str
        The packages it names.
    """

    folder: str
    name: str
    manifest: str
    framework: str
    icon: str
    stack: tuple
    runs_on: str
    needs: frozenset


def named_in(text):
    """
    Take the name of a repo from its package.json.

    Parameters
    ----------
    text : str
        The file. Empty when there is none.

    Returns
    -------
    str
        ``acme`` for ``@acme/root``. Empty when it has no name, or only ``root``.
    """
    name = parse_settings(text).get("name")
    if not name or not isinstance(name, str) or name == "root":
        return ""
    return name.removeprefix("@").removesuffix("/root") if name.endswith("/root") else name


def find_apps(texts, title):
    """
    Find the apps of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.
    title : str
        The repo's own name.

    Returns
    -------
    list of App
        By folder. None for a library, and for a repo that doesn't say how it is started.
    """
    said, files = {}, {}
    for path in sorted(texts):
        folder, name = posixpath.split(path)
        files.setdefault(folder, []).append(name)
        if name in ("package.json", "project.json"):
            said[path] = parse_settings(texts[path])
    top, python = _needs(said.get("package.json", {})), python_parts(texts)
    shared = {name for package in said.values() for name in _needs(package)}
    found = []
    for folder, names in sorted(files.items()):
        if not folder or ASIDE.search(folder):
            continue
        if _is_app(folder, names, said, shared):
            found.append(_app(folder, folder.rpartition("/")[2], names, said, top))
        elif folder in python and _is_python_app(python[folder], names, python):
            found.append(_python_app(python[folder], folder.rpartition("/")[2], names))
    nx = any(path.endswith("project.json") for path in said)  # there the start command of the repo starts one of the others
    root = said.get("package.json")
    if "" in python and python[""].framework and not (root and _is_started(root)):  # its package.json only has tools
        return [_python_app(python[""], title, files[""]), *found]
    if root is not None and not nx and (_is_started(root) or not found and any(_place(name) for name in files[""])):
        found.insert(0, _app("", title, files[""], said, top))
    return found


def apps_beside(texts, title, apps):
    """
    Find the parts of a repo that are started or deployed by themselves, and that aren't on the map since Whorl can't read them.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.
    title : str
        The repo's own name.
    apps : list of App
        The apps on the map.

    Returns
    -------
    list of App
        By folder: an app without TypeScript, or a folder with a Dockerfile, such as a service in Java. None that is in an app
        on the map, or around one.
    """
    others = {app.folder: app for app in find_apps(texts, title)}
    for path in sorted(texts):
        folder, name = posixpath.split(path)
        if folder and _place(name) == DEPLOYED["Dockerfile"] and not ASIDE.search(folder):
            others.setdefault(f"{folder}/", _app(folder, folder.rpartition("/")[2], [name], {}, frozenset()))
    known = [app.folder for app in apps]
    return [
        others[folder]
        for folder in sorted(others)
        if not any(one.startswith(folder) or one and folder.startswith(one) for one in known)
    ]


def _is_app(folder, names, said, shared):
    """
    Tell whether a folder is an app.

    Parameters
    ----------
    folder : str
        The folder.
    names : list of str
        The settings files in it.
    said : dict of str to dict
        Every ``package.json`` and ``project.json``, read.
    shared : set of str
        The packages that others need. One of those is a part of what needs it, even when it can be started for a look.

    Returns
    -------
    bool
        Whether something in it says that it is started or deployed by itself.
    """
    if (project := said.get(f"{folder}/project.json")) and project.get("projectType"):
        return project["projectType"] == "application"
    package = said.get(f"{folder}/package.json")
    return package is not None and (
        any(_place(name) for name in names) or package.get("name") not in shared and _is_started(package)
    )


def _is_python_app(part, names, parts):
    """
    Tell whether a folder with a list of Python packages is an app.

    Parameters
    ----------
    part : python.Part
        The folder.
    names : list of str
        The settings files in it.
    parts : dict of str to python.Part
        All such folders. A part that another one needs belongs to that one.

    Returns
    -------
    bool
        Whether a file deploys it, or it is built on a framework.
    """
    if any(part.name and part.name.lower().replace("_", "-") in other.needs for other in parts.values()):
        return False
    return any(_place(name) for name in names) or part.framework is not None


def _python_app(part, name, names):
    """
    Describe a Python app.

    Parameters
    ----------
    part : python.Part
        Its folder.
    name : str
        What to call it.
    names : list of str
        The settings files in it.

    Returns
    -------
    App
        The app.
    """
    framework, icon = part.framework or ("Python", "cog")
    before = f"{part.folder}/" if part.folder else ""
    return App(before, name, part.lists[0], framework, icon, tuple(part.stack[:MOST_TOLD]), _runs_on(names), frozenset(part.needs))


def _runs_on(names):
    """
    Say where an app runs.

    Parameters
    ----------
    names : list of str
        The settings files in its folder.

    Returns
    -------
    str
        The places, each with the file that says so.
    """
    places = sorted({(_place(one), one) for one in names if _place(one)})
    return " · ".join(dict.fromkeys(f"{place} ({one})" for place, one in places)) or "not said in the repo"


def _is_started(package):
    """
    Tell whether a package has a command that starts it.

    Parameters
    ----------
    package : dict
        Its ``package.json``.

    Returns
    -------
    bool
        Whether it has.
    """
    scripts = package.get("scripts")
    for name in ("start", "dev", "serve", "start:prod", "start:dev") if isinstance(scripts, dict) else ():
        command = scripts.get(name)
        if isinstance(command, str) and RUNNERS.search(command) and not (BUILDS.search(command) or PASSED_ON.search(command)):
            return True
    return False


def _place(name):
    """
    Say where a settings file makes a part run.

    Parameters
    ----------
    name : str
        The file's name.

    Returns
    -------
    str or None
        The place, or None for a file that says nothing about it.
    """
    return DEPLOYED.get("Dockerfile" if re.fullmatch(r"Dockerfile(\.(?!dockerignore)[\w-]+)?", name) else name)


def _app(folder, name, names, said, top):
    """
    Describe an app.

    Parameters
    ----------
    folder : str
        Its folder.
    name : str
        What to call it.
    names : list of str
        The settings files in it.
    said : dict of str to dict
        Every ``package.json`` and ``project.json``, read.
    top : dict of str to str
        What the repo's own ``package.json`` needs. Apps without one of their own share it.

    Returns
    -------
    App
        The app.
    """
    before = f"{folder}/" if folder else ""
    own = said.get(f"{before}package.json")
    needs = _needs(own) if own is not None else top
    framework, icon = next(((label, icon) for package, label, icon in FRAMEWORKS if package in needs), ("", "cog"))
    if own is None:  # an app of an Nx repo shares the packages of all: what builds it says what it is
        framework, icon = _built_by(said.get(f"{before}project.json", {}), needs) or (framework, icon)
    versions = {label: needs[package] for package, label, *_ in (*FRAMEWORKS, *TOOLS) if package in needs}
    others = [label for _, label in TOOLS if label in versions] if own is not None else []
    stack = tuple(f"{label} {versions[label]}".strip() for label in [*([framework] if framework in versions else []), *others])
    manifest = "package.json" if own is not None else "project.json"
    return App(before, name, manifest, framework, icon, stack[:MOST_TOLD], _runs_on(names), frozenset(needs))


def seen_in(packages):
    """
    Tell what code is built on by what it uses, for an app whose own files don't say.

    Parameters
    ----------
    packages : set of str
        The packages it calls.

    Returns
    -------
    tuple of (str, str) or None
        The framework and its pictogram.
    """
    if "@nestjs/common" in packages:
        packages = {*packages, "@nestjs/core"}
    return next(((label, icon) for package, label, icon in FRAMEWORKS if package in packages), None)


def _built_by(project, needs):
    """
    Read what an app of an Nx repo is built on.

    Parameters
    ----------
    project : dict
        Its ``project.json``.
    needs : dict of str to str
        The packages of the whole repo.

    Returns
    -------
    tuple of (str, str) or None
        The framework and its pictogram.
    """
    text = json.dumps(project.get("targets", {}))
    if "angular" in text:
        return "Angular", "browser"
    if '"node"' in text or "@nx/js:node" in text or "target-node" in text:
        return next(((label, icon) for package, label, icon in FRAMEWORKS if icon == "gate" and package in needs), None)
    return None


def _needs(package):
    """
    List the packages that a ``package.json`` names.

    Parameters
    ----------
    package : dict
        The file, read.

    Returns
    -------
    dict of str to str
        The main version of each, by name. Nothing where it states none.
    """
    found = {}
    for part in ("devDependencies", "peerDependencies", "dependencies"):
        listed = package.get(part)
        for name, version in listed.items() if isinstance(listed, dict) else ():
            number = (
                re.search(r"\d+", version) if isinstance(version, str) and not version.startswith(("workspace:", "npm:")) else None
            )
            found[name] = number[0] if number else ""
    return found
