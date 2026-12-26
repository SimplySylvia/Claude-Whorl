"""Tests for `whorl_core.platform.match`: which app each part runs, why, and when nothing is said."""

import json

import pytest

from whorl_core.platform.match import SAID, place_apps, runs_on
from whorl_core.platform.said import BadOverrides, read_said, say_runs
from whorl_core.system.apps import find_apps


def app(framework="express"):
    """
    Write the ``package.json`` of an app.

    Parameters
    ----------
    framework : str, optional
        What it is built on.

    Returns
    -------
    str
        The file.
    """
    return json.dumps({"scripts": {"start": "node index.js"}, "dependencies": {framework: "1"}})


def matched(texts, said=None, title="shop"):
    """
    Match the first platform of a repo.

    Parameters
    ----------
    texts : dict of str to str
        The settings files.
    said : dict of str to (str or None), optional
        What people said.
    title : str, optional
        The repo's name.

    Returns
    -------
    dict of str to tuple of (str, str)
        The app's folder and the reason, by the part's name.
    """
    apps = {"apps/api/package.json": app(), "apps/web/package.json": app("next"), **texts}
    (first, *_) = place_apps(apps, find_apps(apps, title), title, said)
    names = {part.address: part.name for part in first.platform.parts}
    return {names[address]: tuple(one)[:2] for address, one in first.matches.items()}


def compose(**services):
    """
    Write a Compose file.

    Parameters
    ----------
    **services : dict
        The settings of each service.

    Returns
    -------
    dict of str to str
        The file by its name.
    """
    return {"compose.yml": json.dumps({"services": services})}


def test_the_dockerfile_says_most():
    """The folder it is in counts before any name, and one at the top counts when it names one app."""
    files = compose(one={"build": "apps/api", "image": "x/web"}, two={"build": {"context": ".", "dockerfile": "docker/Dockerfile"}})
    files["docker/Dockerfile"] = "FROM node\nCOPY apps/web ./apps/web\n"
    assert matched(files) == {
        "one": ("apps/api/", "built from apps/api/Dockerfile"),
        "two": ("apps/web/", "docker/Dockerfile names its folder"),
    }


@pytest.mark.parametrize(
    ("name", "image", "app_folder"),
    [
        ("runner", "ghcr.io/acme/shop-api:1", "apps/api/"),
        ("shop-prod-api", "ghcr.io/acme/x", "apps/api/"),
        ("apis", "x", "apps/api/"),
        ("api", "acme/web", None),  # two reasons, two apps
        ("billing", "acme/billing", None),
        ("web", "postgres:17", None),
    ],
)
def test_names(name, image, app_folder):
    """
    A name counts by the words that tell it from others.

    Parameters
    ----------
    name : str
        The name of the part.
    image : str
        Its image.
    app_folder : str or None
        The app it runs.
    """
    found = matched(compose(**{name: {"image": image}, "other": {"image": "acme/other"}}))
    assert found.get(name, (None,))[0] == app_folder


def test_a_worker_beside_its_server():
    """What runs the same image as something that is matched runs the same app."""
    found = matched(compose(api={"image": "acme/all:1"}, jobs={"image": "acme/all:1"}, more={"image": "acme/other"}))
    assert found == {"api": ("apps/api/", "it is called api"), "jobs": ("apps/api/", "it runs the same image as api")}


def test_a_port_that_only_two_have():
    """An unusual port joins them. One that many use doesn't."""
    dockerfiles = {"apps/api/Dockerfile": "EXPOSE 4123", "apps/web/Dockerfile": "EXPOSE 3000"}
    files = compose(one={"image": "acme/x", "expose": [4123]}, two={"image": "acme/y", "expose": [3000]})
    assert matched({**files, **dockerfiles}) == {"one": ("apps/api/", "both listen on port 4123")}


def test_the_image_that_another_file_builds():
    """A cloud's files name an image, and the Compose file says where it is built."""
    cloud = """
      resource "google_cloud_run_v2_service" "x" {
        name = "x"
        template { containers { image = "gcr.io/acme/thing" } }
      }
    """
    texts = {"main.tf": cloud, **compose(y={"image": "acme/thing", "build": "apps/web"})}
    assert matched(texts) == {"x": ("apps/web/", "built from apps/web/Dockerfile")}
    apps = {"apps/web/package.json": app("next"), **texts}
    assert runs_on(place_apps(apps, find_apps(apps, "shop"), "shop")) == {"apps/web/": "Cloud Run · x (main.tf)"}


def test_what_a_person_says_wins(git):
    """It is kept in the repo's own file beside whatever else is in it, and an app that is gone is passed over."""
    files = compose(api={"image": "acme/api"}, web={"image": "acme/web"}, x={"image": "acme/x"})
    place = git.root / ".whorl" / "overrides.json"
    place.parent.mkdir()
    place.write_text('{"flows": {"a": "b"}}')
    for part, folder in (("api", None), ("x", "apps/web"), ("web", "apps/gone")):
        say_runs(git.root, part, folder)
    assert json.loads(place.read_text())["flows"] == {"a": "b"}
    assert matched(files, read_said(git.root)) == {"x": ("apps/web/", SAID), "web": ("apps/web/", "the image is called web")}
    place.write_text("<<<<<<< HEAD")
    with pytest.raises(BadOverrides):
        read_said(git.root)
