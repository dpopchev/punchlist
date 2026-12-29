"""The README says how a conflict is settled in the view, by which keys and what each leaves.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count; the bottom edge of the panel is compared as it stands.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_TEXT = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
_README = " ".join(_TEXT.split())


def test_the_panel_shown_has_its_keys_on_its_bottom_edge() -> None:
    assert (
        "╰─ m keeps mine, t takes theirs, u undoes, j next, k previous, q closes ───────╯\n"
    ) in _TEXT


def test_it_says_which_key_keeps_which_version() -> None:
    assert (
        "`m` keeps the version of this machine for the conflict shown and `t` takes the version "
        "of Google, each whole"
    ) in _README


def test_it_says_each_choice_is_saved_at_once_and_holds() -> None:
    assert (
        "Each choice is saved to the store at once, so it holds after `q` and a new run" in _README
    )


def test_it_says_what_a_push_and_the_status_make_of_each() -> None:
    assert (
        "a version kept is a change made here that `punch status` lists and `punch push` sends, "
        "and a version taken is none"
    ) in _README


def test_it_says_what_the_last_choice_brings() -> None:
    assert (
        "With the last conflict settled the panel closes and the other changes of Google come "
        "into the store in the same save, so `punch push` sends at once, with no pull between"
    ) in _README


def test_it_says_when_a_task_deleted_here_and_taken_comes_back() -> None:
    assert (
        "a task or a task list deleted here and taken from Google comes back with the last "
        "choice, not before"
    ) in _README


def test_it_says_what_holds_while_a_conflict_is_left() -> None:
    assert (
        "While one is left a push is refused as before, and `punch pull` shows those left alone"
    ) in _README


def test_it_says_u_takes_a_choice_back_in_the_panel_and_in_the_view() -> None:
    assert (
        "`u` in the panel takes back the last choice made since it was opened and shows that "
        "conflict again, and `u` in the view takes back a choice as any other change of the run"
    ) in _README


def test_it_says_a_choice_that_cannot_be_saved_closes_the_panel() -> None:
    assert (
        "If the store cannot be saved, the panel closes, the line under the columns says that the "
        "change was not saved, and the conflict still waits"
    ) in _README


def test_it_says_the_view_leaves_the_file_of_the_reading() -> None:
    assert "the view never removes it, also with the last conflict settled" in _README


def test_the_section_on_undoing_names_the_choice() -> None:
    assert "and a version chosen for a conflict." in _README


def test_the_section_on_the_pull_says_the_view_settles_each() -> None:
    assert "so `punch` shows the same conflicts and settles each by a key" in _README


def test_the_section_on_the_push_names_the_view_as_a_way_on() -> None:
    assert "which takes those of Google, or a choice for each in the view" in _README


def test_it_no_longer_says_the_panel_changes_nothing() -> None:
    assert "The panel changes nothing" not in _README
