"""The view takes no name from the settings module: its module imports nothing from it."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "punchlist"


def _imported(module: str) -> set[str]:
    """The punchlist modules the module imports, by name."""
    tree = ast.parse((PACKAGE / f"{module}.py").read_text(encoding="utf-8"))
    return {
        node.module.removeprefix("punchlist.")
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("punchlist.")
    }


def test_the_view_imports_nothing_from_the_settings_module() -> None:
    assert "config" not in _imported("view")
