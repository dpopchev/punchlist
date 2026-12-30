"""The README says which changes made in the demo of a first run make the first pull refuse, and
the line that refuses it.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not matter.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_a_demo_changed_here_is_not_replaced_with_no_question() -> None:
    assert "unless the demo was changed here" in _README


def test_the_readme_says_a_task_added_to_the_demo_counts() -> None:
    assert "a task added, marked done or deleted there" in _README


def test_the_readme_says_any_other_change_of_a_task_of_the_demo_counts() -> None:
    assert "or changed there in any other way" in _README


def test_the_readme_says_a_task_list_changed_in_the_demo_counts() -> None:
    assert "or a task list added, renamed or deleted there" in _README


def test_the_readme_says_a_store_written_before_this_one_counts_no_change() -> None:
    assert "a store written before this one count no change" in _README


def test_the_readme_gives_the_line_that_refuses_the_pull() -> None:
    assert (
        "Nothing pulled: 1 change made on this machine would be replaced, and the store holds no "
        "pull to merge against. Run punch pull --force to pull anyway."
    ) in _README
