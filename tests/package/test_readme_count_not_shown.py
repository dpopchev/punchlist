"""The README says the count of a pull counts the tasks not shown below a deleted task.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_counts_each_subtask_not_shown_of_a_deleted_task() -> None:
    assert "each of its subtasks, the tasks not shown too, one more" in _README


def test_the_readme_no_longer_says_the_hidden_subtasks_are_counted_too() -> None:
    assert "each of its subtasks, the hidden ones too, one more" not in _README
