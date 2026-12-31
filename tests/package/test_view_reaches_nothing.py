"""The view sends no request and reads no client file: no module it runs imports one that does."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "punchlist"

# The modules the view runs through, from the entry of the view to its shell.
_VIEW_MODULES = (
    *("overview", "sync", "view", "view_app", "outline", "detail"),
    *("reading", "conflict", "conflict_panel", "side"),
)
# The modules that reach a server or read the client file.
_REACHING = ("client", "http_json", "loopback", "login", "pull", "push", "account", "browser")


def _imported(module: str) -> set[str]:
    """The punchlist modules the module imports, by name."""
    tree = ast.parse((PACKAGE / f"{module}.py").read_text(encoding="utf-8"))
    return {
        node.module.removeprefix("punchlist.")
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("punchlist.")
    }


@pytest.mark.parametrize("module", [m for m in _VIEW_MODULES if (PACKAGE / f"{m}.py").exists()])
def test_a_module_of_the_view_imports_none_that_reaches_a_server_or_the_client_file(
    module: str,
) -> None:
    assert _imported(module).isdisjoint(_REACHING)
