"""Where the boxes of the first picture stand, and that they stay there."""

import json
import subprocess
from pathlib import Path

import pytest
from whorl_core.system.places import PLACE, keep_places, place_boxes, read_places

WHORL = Path(__file__).resolve().parents[2] / "whorl"


def picture(apps, services, wires=None):
    """
    Make a first picture without places.

    Parameters
    ----------
    apps : iterable of str
        The folder of each app.
    services : dict of str to str
        The kind of each service, by its name.
    wires : iterable of tuple of (str, str), optional
        What uses what. By default every app uses every service.

    Returns
    -------
    dict
        The picture.
    """
    boxes = [{"id": f"system#{app}", "kind": "service", "label": app, "repo": {"path": app}} for app in apps]
    boxes += [{"id": f"system#{name}", "kind": kind, "label": name} for name, kind in services.items()]
    wires = [(app, name) for app in apps for name in services] if wires is None else wires
    return {"nodes": boxes, "edges": [{"from": f"system#{start}", "to": f"system#{end}"} for start, end in wires]}


def places(system, known=None):
    """
    Place the boxes.

    Parameters
    ----------
    system : dict
        The picture.
    known : dict, optional
        The places that are kept.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row of each, by what it says.
    """
    place_boxes(system, known)
    found = {box["label"]: (box["pos"]["x"], box["pos"]["y"]) for box in system["nodes"]}
    assert len(set(found.values())) == len(found)
    return found


def test_apps_then_stores_then_outside_services():
    found = places(picture(["api"], {"Bull": "queue", "Redis": "db", "Stripe": "external"}))
    assert found == {"api": (0, 0), "Bull": (1, 0), "Redis": (1, 1), "Stripe": (2, 0)}


def test_what_nothing_touches_stands_below():
    found = places(picture(["api", "docs"], {"Redis": "db"}, [("api", "Redis")]))
    assert found == {"api": (0, 0), "Redis": (1, 0), "docs": (0, 1)}


def test_a_new_box_moves_no_other():
    services = {"Redis": "db", "Stripe": "external"}
    before = places(picture(["api"], services))
    after = places(picture(["admin", "api"], {"Bull": "queue", **services, "Slack": "external"}), before)
    assert {name: after[name] for name in before} == before
    assert (after["Bull"][0], after["Slack"][0], after["admin"][0]) == (1, 2, 0)


def test_two_boxes_kept_in_one_place_come_apart():
    found = places(picture(["api"], {"Redis": "db", "Stripe": "external"}), {"api": (0, 0), "Redis": (1, 0), "Stripe": (1, 0)})
    assert (found["api"], found["Redis"]) == ((0, 0), (1, 0))


def test_the_file_keeps_a_box_that_went_until_its_place_is_needed(tmp_path):
    first = picture(["api"], {"Redis": "db"})
    places(first)
    assert keep_places(tmp_path, first) is True
    assert keep_places(tmp_path, first) is False
    second = picture(["api"], {"Stripe": "external"})
    places(second, read_places(tmp_path))
    keep_places(tmp_path, second)
    kept = read_places(tmp_path)
    assert kept["api"] == (0, 0)
    assert ("Redis" in kept) == (kept["Stripe"] != (1, 0))


@pytest.mark.parametrize("text", ["<<<<<<< HEAD\n{}", "[]", '{"system": 3}', "{}"])
def test_a_broken_file_is_left_alone(tmp_path, text):
    (tmp_path / ".whorl").mkdir()
    (tmp_path / PLACE).write_text(text)
    one = picture(["api"], {})
    places(one, read_places(tmp_path))
    assert keep_places(tmp_path, one) is None
    assert (tmp_path / PLACE).read_text() == text


def test_nonsense_in_a_line_counts_as_no_place(tmp_path):
    (tmp_path / ".whorl").mkdir()
    (tmp_path / PLACE).write_text(json.dumps({"system": {"a": [0, 1], "b": [0], "c": "x", "d": [-1, 0], "e": [True, 0]}}))
    assert read_places(tmp_path) == {"a": (0, 1)}


def test_export_keeps_the_places_and_says_so(git, write):
    write({"package.json": '{"name": "shop", "scripts": {"start": "node a.js"}}', "a.ts": "export function a() { return 1 }\n"})
    run = [str(WHORL), "export", str(git.root)]
    said = [subprocess.run(run, capture_output=True, text=True, check=True).stdout for _ in range(2)]
    assert ["layout.json" in one for one in said] == [True, False]
    assert (git.root / PLACE).read_text(encoding="utf-8") == '{\n  "system": {\n    ".": [0, 0]\n  }\n}\n'
