"""The functional tests of the ten tour steps import one first-run helper, no copy of it."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the sources of the functional tests

FUNCTIONAL = Path(__file__).resolve().parents[1] / "functional"
SHARED = "tour_first_run"
TOUR_TESTS = [
    "test_mark_done_tour.py",
    "test_add_task_tour.py",
    "test_edit_title_tour.py",
    "test_delete_task_tour.py",
    "test_detail_edit_tour.py",
    "test_keys_tour.py",
    "test_nest_tour.py",
    "test_scroll_detail_tour.py",
    "test_task_list_tour.py",
    "test_undo_tour.py",
]


def _tree(name: str) -> ast.Module:
    """The syntax tree of a file of the functional tests."""
    return ast.parse((FUNCTIONAL / name).read_text(encoding="utf-8"))


def _helpers_defined(name: str) -> list[str]:
    """The functions of the file that are not tests, the helpers it defines itself."""
    return [
        node.name
        for node in _tree(name).body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("test_")
    ]


def _imports_shared_helper(name: str) -> bool:
    """Whether the file imports the first-run helper by its name from the shared module."""
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == SHARED
        and any(alias.name == "first_run_tasks" for alias in node.names)
        for node in _tree(name).body
    )


def test_no_tour_step_defines_a_helper_of_its_own() -> None:
    copies = [name for name in TOUR_TESTS if _helpers_defined(name)]
    assert copies == []


def test_each_tour_step_imports_the_shared_helper() -> None:
    unshared = [name for name in TOUR_TESTS if not _imports_shared_helper(name)]
    assert unshared == []


def test_the_shared_module_defines_the_helper() -> None:
    assert "first_run_tasks" in _helpers_defined(f"{SHARED}.py")
