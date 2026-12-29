"""The README says how the view shows the conflicts a pull met, what it keeps for that and where.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count; the rows of the panel are compared as they stand.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_TEXT = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
_README = " ".join(_TEXT.split())


def test_it_shows_the_first_conflict_as_the_panel_draws_it() -> None:
    assert (
        "│ Alpha (Errands): changed on this machine and at Google                       │\n"
        "│   ~ title      this machine  Alpha here                                      │\n"
        "│                Google        Alpha at Google                                 │\n"
    ) in _TEXT


def test_it_gives_the_line_that_says_how_many_wait() -> None:
    assert "`Sync: Google Tasks. 3 conflicts with Google wait: c shows them.`" in _README


def test_it_says_which_keys_show_the_next_and_the_one_before() -> None:
    assert "`j` shows the next conflict and `k` the one before" in _README


def test_it_says_which_keys_scroll_a_long_conflict() -> None:
    assert "`Ctrl+d` and `Ctrl+u` scroll a conflict higher than the terminal" in _README


def test_it_says_which_keys_close_the_panel() -> None:
    assert "`c`, `Esc` and `q` close the panel; `q` there does not leave the view" in _README


def test_it_says_a_long_value_is_wrapped_and_never_cut() -> None:
    assert "A value longer than its row is wrapped and never cut" in _README


def test_it_says_every_way_of_a_conflict_is_shown() -> None:
    assert "Every conflict a pull can meet is shown there" in _README


def test_it_says_the_panel_changes_nothing() -> None:
    assert (
        "The panel changes nothing: this version settles the conflicts with `punch pull --mine` "
        "or `punch pull --theirs` alone."
    ) in _README


def test_it_says_the_view_reaches_no_network_and_where_the_reading_is_kept() -> None:
    assert (
        "The view reaches no network. What Google lists is kept by the pull in the file "
        "`store.google.json` beside the store file"
    ) in _README


def test_it_says_when_the_reading_is_removed_and_when_it_is_left() -> None:
    assert (
        "a pull that leaves none, or a push that sends, removes it; a push refused and a dry run "
        "leave it."
    ) in _README


def test_it_says_c_does_nothing_with_no_conflict() -> None:
    assert "the line under the columns names the sync alone and `c` does nothing." in _README


def test_it_gives_the_line_of_a_pull_that_cannot_write_or_remove_the_file() -> None:
    assert (
        "`The version of Google kept for the view could not be written:` and the cause, or "
        "`could not be removed:`"
    ) in _README


def test_it_says_a_push_that_cannot_remove_the_file_sends_nothing() -> None:
    assert "a push that cannot remove it sends nothing, says so in one line" in _README


def test_the_section_on_the_view_says_its_line_counts_the_conflicts() -> None:
    assert (
        "The line that says which sync is set up stays under the frame, and says how many "
        "conflicts wait after a pull that met some"
    ) in _README


def test_the_section_on_the_pull_says_what_google_lists_is_kept() -> None:
    assert (
        "What Google lists is then kept in a file beside the store, so `punch` shows the same "
        "conflicts"
    ) in _README


def test_the_section_on_the_files_names_the_file_of_the_reading() -> None:
    assert (
        "While conflicts wait, what Google lists is in a file of the same folder named after the "
        "store, `store.google.json` beside `store.json`, which only the user can read."
    ) in _README


def test_the_section_on_the_keys_names_the_group_of_the_conflicts() -> None:
    assert "the detail, the conflicts, undoing, quitting and the keys of the panel itself" in (
        _README
    )


def test_it_no_longer_says_one_screen_alone_stands_in_front_of_the_view() -> None:
    assert "It is the one screen that stands in front of the view" not in _README
