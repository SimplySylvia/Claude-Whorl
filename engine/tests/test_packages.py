"""Installing what the engine needs, the first time it is needed."""

import subprocess
import sys

import pytest

from whorl_core import packages


def test_nothing_is_installed_twice(plugin_data, monkeypatch):
    monkeypatch.setattr(packages, "_install", lambda folder, needed: pytest.fail("it installed again"))
    packages.ready()


def test_it_says_why_when_nothing_can_install_them(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path))
    failed = subprocess.CompletedProcess([], 1, "", "ERROR: no route to host\n")
    monkeypatch.setattr(packages.subprocess, "run", lambda command, **_: failed)
    with pytest.raises(packages.PackagesMissing, match="needs the internet once(.|\n)*pip: ERROR: no route(.|\n)*uv: "):
        packages.ready()
    assert list((tmp_path / "packages").iterdir()) == []


def test_what_draws_is_a_list_of_its_own(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path))
    asked = []
    monkeypatch.setattr(packages, "_install", lambda folder, needed: asked.append((folder.name, needed.file.name)))
    said = []
    packages.ready(said.append)
    packages.ready(said.append, packages.DRAWING)
    assert [file for _, file in asked] == ["requirements.txt", "requirements-draw.txt"] and asked[0][0] != asked[1][0]
    assert said[1] == "getting what draws a PNG ready. This happens once."


def test_uv_does_it_when_pip_is_not_there(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path))
    monkeypatch.setattr(packages.sys, "path", list(sys.path))
    tried = []

    def run(command, **_):
        """
        Stand in for the installers.

        Parameters
        ----------
        command : list of str
            The command.
        **_ : object
            How to run it, which doesn't matter here.

        Returns
        -------
        subprocess.CompletedProcess
            A failure for pip and a success for uv.
        """
        tried.append(command[0])
        return subprocess.CompletedProcess(command, int(command[0] != "uv"), "", "No module named pip")

    monkeypatch.setattr(packages.subprocess, "run", run)
    packages.ready()
    assert tried == [sys.executable, "uv"] and len(list((tmp_path / "packages").iterdir())) == 1
