"""The docstrings of the task module on the tasks below a task say the tasks not shown.

The module is read as text and its words joined by single spaces, so a line break does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the task module of the checkout

_ROOT = Path(__file__).resolve().parents[2]
_TASK = " ".join((_ROOT / "src/punchlist/task.py").read_text(encoding="utf-8").split())


def test_the_docstring_of_the_subtree_says_a_task_not_shown_is_one_below_it() -> None:
    assert "A task not shown is one below it as well as a shown one" in _TASK


def test_the_docstring_of_the_subtree_no_longer_says_a_hidden_task_is_one_below_it() -> None:
    assert "A hidden task is one below it" not in _TASK


def test_the_docstring_of_the_removal_says_the_ones_not_shown_below_the_task_go_with_it() -> None:
    assert "the ones not shown below the task go with it" in _TASK


def test_the_docstring_of_the_removal_no_longer_says_the_hidden_ones_below_go_with_it() -> None:
    assert "the hidden ones below the task go with it" not in _TASK


def test_the_docstring_of_the_indent_says_the_ones_not_shown_too_take_a_position() -> None:
    assert "every subtask it holds, the ones not shown too," in _TASK


def test_the_docstring_of_the_indent_no_longer_says_the_hidden_ones_too_take_a_position() -> None:
    assert "every subtask it holds, the hidden ones too," not in _TASK


def test_the_docstring_of_the_outdent_says_the_ones_not_shown_too_are_a_subtask() -> None:
    assert "a task that has a subtask, the ones not shown too, the first shown sibling" in _TASK


def test_the_docstring_of_the_outdent_no_longer_says_the_hidden_ones_too_are_a_subtask() -> None:
    assert "a task that has a subtask, hidden ones too, the first shown sibling" not in _TASK
