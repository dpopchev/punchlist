"""The README names the scroll keys of the detail and says where they act.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_has_a_section_on_reading_a_long_detail() -> None:
    assert "## Reading a long detail" in _README


def test_the_readme_names_ctrl_d_and_what_it_does() -> None:
    assert "`Ctrl+d` scrolls the rows down by half the column" in _README


def test_the_readme_names_ctrl_u_and_what_it_does() -> None:
    assert "`Ctrl+u` up by half the column" in _README


def test_the_readme_names_ctrl_e_and_what_it_does() -> None:
    assert "`Ctrl+e` down by one row" in _README


def test_the_readme_names_ctrl_y_and_what_it_does() -> None:
    assert "`Ctrl+y` up by one row" in _README


def test_the_readme_says_the_scroll_keys_act_on_the_detail_alone() -> None:
    assert "They scroll the detail and nothing else" in _README


def test_the_readme_says_the_selected_field_stays_in_view() -> None:
    assert (
        "While the focus is on the detail, the field selected stays in view,"
        " at least one row of it." in _README
    )


def test_the_readme_says_h_leaves_the_detail_drawn_from_its_first_row() -> None:
    assert (
        "`h` leaves the detail, which is then drawn from its first row, its title, as it is before"
        " the focus first moves onto it" in _README
    )


def test_the_readme_says_the_keys_panel_has_a_row_for_each() -> None:
    assert "have a row each" in _README
