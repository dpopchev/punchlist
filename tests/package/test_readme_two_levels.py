"""The README says that two levels of subtasks are a conflict and what each side does with them.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_TEXT = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
_README = " ".join(_TEXT.split())


def test_it_counts_two_levels_of_subtasks_among_the_conflicts() -> None:
    assert (
        "Google keeps one level of subtasks, so a task made a subtask on one side that holds a "
        "subtask on the other is a conflict too"
    ) in _README


def test_it_shows_the_block_of_such_a_conflict() -> None:
    assert (
        "Bravo (Errands): made a subtask on this machine, given a subtask at Google\n"
        "  ~ parent     this machine  Alpha\n"
        "               Google        (none)\n"
        "  + task       Google        Bravo Sub, under Bravo\n"
    ) in _TEXT


def test_it_says_where_the_other_sides_subtask_goes() -> None:
    assert (
        "a subtask that side does not have becomes a top-level task, after the task it was under "
        "and its new parent"
    ) in _README


def test_it_says_that_a_store_left_with_two_levels_is_shown_the_same_way() -> None:
    assert (
        "A store that punch 0.1.0 or another earlier version left with two levels of subtasks is "
        "shown the same way by the next pull."
    ) in _README
