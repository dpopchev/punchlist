"""The README says in which order a subtask leaves a task that is made a subtask itself (B-0049).

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_it_says_that_the_subtask_leaves_before_its_task_is_made_a_subtask() -> None:
    assert "A subtask that goes elsewhere is moved before that move too" in _README


def test_it_says_what_is_sent_when_two_tasks_wait_for_each_other() -> None:
    assert (
        "Where two such moves wait for each other, as when a task and its subtask are both made "
        "subtasks of the task above, one task is sent before the sibling shown above it, and that "
        "sibling takes its place above it when it is sent."
    ) in _README


def test_it_excepts_that_case_from_the_order_of_a_task_after_another() -> None:
    assert "save where two moves wait for each other as said above" in _README
