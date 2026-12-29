"""The README says where the subtasks of a task that is not shown stand.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_the_subtasks_of_a_task_not_shown_stand_together() -> None:
    assert "The subtasks of a task that is not shown stand together at the top level" in _README


def test_the_readme_says_they_are_not_indented() -> None:
    assert "stand together at the top level, not indented," in _README


def test_the_readme_says_where_they_stand() -> None:
    assert "at the place that task would take among the open tasks by its position" in _README


def test_the_readme_says_they_keep_their_own_order() -> None:
    assert "in their own order, and `J` and `K` move one of them among them alone" in _README


def test_the_readme_no_longer_says_a_subtask_whose_parent_is_not_shown_stands_at_the_top() -> None:
    assert "A subtask whose parent is not shown stands at the top level" not in _README
