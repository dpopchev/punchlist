"""The README says which changes of Google in a task list deleted here are a conflict and how they
are shown.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count; the block of the example is compared as it stands.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_TEXT = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
_README = " ".join(_TEXT.split())


def test_it_names_each_change_that_is_a_conflict() -> None:
    assert (
        "a task list deleted here that Google gave another title, or in which Google added or "
        "deleted a task or gave one another title, other notes, another due date, another status, "
        "another parent or another position"
    ) in _README


def test_it_shows_the_block_of_a_task_changed_there() -> None:
    assert (
        "Old (task list): deleted on this machine and changed at Google\n"
        "  - task list  this machine  deleted\n"
        "  ~ task       Google        Foxtrot\n"
    ) in _TEXT


def test_it_says_what_is_compared_of_a_task_list_deleted_by_version_0_1_0() -> None:
    assert (
        "A task list deleted here by punch 0.1.0 and not yet pushed was remembered by its titles "
        "alone"
    ) in _README


def test_it_says_which_change_stays_unseen_in_such_a_task_list() -> None:
    assert "any other change of a task stays unseen" in _README


def test_it_says_how_the_push_counts_a_task_retitled_in_such_a_task_list() -> None:
    assert "a task retitled there counts as two changes" in _README


def test_it_says_how_the_push_counts_the_tasks_of_a_task_list_deleted_here() -> None:
    assert "the tasks of a task list deleted here count as those of any other" in _README


def test_it_says_a_deleted_task_list_is_not_deleted_task_by_task() -> None:
    assert "whatever the tasks it held, and not task by task" in _README
