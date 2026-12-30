"""The docstrings of the view on dd say the tasks not shown, not the hidden ones.

The module is read as text and its words joined by single spaces, so a line break does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the view module of the checkout

_ROOT = Path(__file__).resolve().parents[2]
_VIEW = " ".join((_ROOT / "src/punchlist/view.py").read_text(encoding="utf-8").split())


def test_the_docstring_of_the_deletion_of_a_task_says_the_tasks_not_shown_go_with_it() -> None:
    assert "its subtasks, the tasks not shown too. The selection stays at the row" in _VIEW


def test_the_docstring_of_the_deletion_of_a_task_no_longer_says_the_hidden_ones_too() -> None:
    assert "its subtasks, the hidden ones too. The selection" not in _VIEW


def test_the_docstring_of_a_task_list_holding_tasks_says_the_tasks_not_shown_too() -> None:
    assert "the tasks not shown too, since they go with it" in _VIEW


def test_the_docstring_of_a_task_list_holding_tasks_no_longer_says_the_hidden_ones_too() -> None:
    assert "the hidden ones too, since they go with it" not in _VIEW
