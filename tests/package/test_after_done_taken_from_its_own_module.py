"""The enum of the setting after_done is taken from its own module, never from the settings module.

Every file of the package and of the tests is read as text. The settings module keeps the name for
its own field; no other file takes the name from there.
"""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the source and the tests as text; no code is run

ROOT = Path(__file__).resolve().parents[2]
_ENUM = "AfterDone"
_SETTINGS = "punchlist.config"


def _taken_from_the_settings_module() -> list[str]:
    """The files that import the enum from the settings module, by their path from the root."""
    files = sorted((ROOT / "src" / "punchlist").glob("*.py"))
    files += sorted((ROOT / "tests").rglob("*.py"))
    return [
        path.relative_to(ROOT).as_posix()
        for path in files
        if any(
            isinstance(node, ast.ImportFrom)
            and node.module == _SETTINGS
            and any(alias.name == _ENUM for alias in node.names)
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        )
    ]


def test_no_file_takes_the_enum_from_the_settings_module() -> None:
    assert _taken_from_the_settings_module() == []
