"""The console scripts the project file declares: punch, and no gtasks."""

import tomllib
from pathlib import Path

import pytest

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"

pytestmark = pytest.mark.edge  # reads the project file


def _scripts() -> dict[str, str]:
    """The console scripts of the project file: the name, and the function it runs."""
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["scripts"]


def test_punch_runs_the_main_of_the_package() -> None:
    assert _scripts().get("punch") == "punchlist.cli:main"


def test_no_script_named_gtasks_is_declared() -> None:
    assert "gtasks" not in _scripts()
