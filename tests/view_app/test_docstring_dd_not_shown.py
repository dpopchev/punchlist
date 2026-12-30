"""The docstring of the app of the view says the tasks not shown on dd, not the hidden ones.

The module is read as text and its words joined by single spaces, so a line break does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the view app module of the checkout

_ROOT = Path(__file__).resolve().parents[2]
_VIEW_APP = " ".join((_ROOT / "src/punchlist/view_app.py").read_text(encoding="utf-8").split())


def test_the_docstring_of_dd_on_a_task_list_with_tasks_says_the_tasks_not_shown_too() -> None:
    assert "tasks, the tasks not shown too, the row at the bottom asks once" in _VIEW_APP


def test_the_docstring_of_dd_on_a_task_list_with_tasks_no_longer_says_the_hidden_ones_too() -> None:
    assert "tasks, the hidden ones too, the row at the bottom asks once" not in _VIEW_APP
