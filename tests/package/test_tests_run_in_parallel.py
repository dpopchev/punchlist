"""make test runs the tests across the cores: the plugin is a development dependency and the
pytest line of the target asks for workers."""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.edge  # reads the project file and the recipe make would run


def test_the_plugin_is_a_development_dependency() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    names = [re.split(r"[<>=!~ ;\[]", line)[0] for line in project["dependency-groups"]["dev"]]
    assert "pytest-xdist" in names


def test_the_pytest_line_of_make_test_asks_for_workers() -> None:
    recipe = subprocess.run(
        ["make", "--dry-run", "test"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    assert re.search(r"\bpytest -n \S+", recipe) is not None
