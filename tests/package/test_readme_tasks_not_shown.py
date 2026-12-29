"""The README says what holds for a task not shown on dd and on the angle key.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_dd_on_a_task_list_takes_the_tasks_not_shown() -> None:
    assert (
        "One that holds tasks, the tasks not shown too, the completed ones while `show_completed` "
        "is `false` included, asks first" in _README
    )


def test_the_readme_no_longer_says_dd_on_a_task_list_takes_the_hidden_ones_too() -> None:
    assert "One that holds tasks, the hidden ones too" not in _README


def test_the_readme_says_dd_on_a_task_takes_the_tasks_not_shown_among_its_subtasks() -> None:
    assert (
        "with all its subtasks, the tasks not shown among them, the completed ones while "
        "`show_completed` is `false` included, so no subtask is left without its parent." in _README
    )


def test_the_readme_no_longer_says_dd_on_a_task_takes_the_hidden_ones_among_them() -> None:
    assert "with all its subtasks, the hidden ones among them" not in _README


def test_the_readme_says_the_angle_key_takes_a_task_with_subtasks_not_shown_too() -> None:
    assert (
        "on a task that has subtasks, the tasks not shown too, the completed ones while "
        "`show_completed` is `false` included, and on a subtask" in _README
    )


def test_the_readme_no_longer_says_the_angle_key_takes_the_hidden_ones_too() -> None:
    assert "on a task that has subtasks, the hidden ones too" not in _README


def test_the_readme_says_a_task_not_shown_is_never_the_task_above() -> None:
    assert "and a task not shown is never it" in _README


def test_the_readme_no_longer_says_a_hidden_task_is_never_the_task_above() -> None:
    assert "and a hidden task is never it" not in _README


def test_the_readme_says_a_subtask_of_a_parent_not_shown_stands_at_its_place() -> None:
    assert (
        "A subtask whose parent is not shown stands with the other subtasks of that parent, "
        "at its place, and keeps its parent in the store, so `>` and `<` both leave it as it is."
        in _README
    )


def test_the_readme_no_longer_says_a_subtask_drawn_at_the_top_level_keeps_its_parent() -> None:
    assert "A subtask drawn at the top level only because its parent is not shown" not in _README
