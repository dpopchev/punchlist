"""The docstrings of the changes of a task say that a task not shown is never reached.

A task not shown is never reached by a row, and a hidden task, in the word of Google, may be shown:
a completed one is, while the setting show_completed is true. The docstrings of the functions of
the module are read from its source, private ones included, with their words joined by single
spaces, so a line break of the docstring does not count.
"""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the source file of the module of the tasks

_SOURCE = Path(__file__).resolve().parents[2] / "src" / "punchlist" / "task.py"


def _docstrings() -> dict[str, str]:
    """The docstring of each function of the module, by its name, words joined."""
    tree = ast.parse(_SOURCE.read_text(encoding="utf-8"))
    return {
        node.name: " ".join((ast.get_docstring(node) or "").split())
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
    }


@pytest.mark.parametrize(
    ("name", "phrase"),
    [
        ("_moved_tasks", "so a task not shown is never one"),
        ("toggled_tasks", "a task not shown is never reached"),
        ("retitled_tasks", "a task not shown is never reached"),
        ("noted_tasks", "a task not shown is never reached"),
        ("dated_tasks", "a task not shown is never reached"),
        ("removed_tasks", "a task not shown is never reached"),
        ("indented_tasks", "a task not shown is never it"),
    ],
)
def test_the_docstring_says_a_task_not_shown_is_never_reached(name: str, phrase: str) -> None:
    assert phrase in _docstrings()[name]


def test_no_docstring_of_the_module_says_a_hidden_task_is_never_reached() -> None:
    assert [name for name, doc in _docstrings().items() if "a hidden task is never" in doc] == []
