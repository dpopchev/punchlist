"""The README says which keys still act while the panel of the keys is over the view, and what
ctrl+q and ctrl+p do in the view.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count. No other key of the view acts while the panel is open, but ctrl+q leaves the app
and ctrl+p does nothing. The command palette of Textual is not offered by the view, so the README
no longer says that ctrl+p opens it.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_no_other_key_of_the_view_acts_while_the_panel_is_open() -> None:
    assert (
        "No other key of the view does anything while it is open, but `Ctrl+q` still leaves the "
        "app and `Ctrl+p` does nothing: an arrow key, `x`, `d`, `u`, `o`, "
        "`J` and the rest move nothing, change nothing and save nothing." in _README
    )


def test_the_readme_says_ctrl_q_leaves_the_app_from_the_columns_and_the_panel() -> None:
    assert (
        "`Ctrl+q` leaves the app from the columns and from the panel of the keys, with the status "
        "0; while the row at the bottom is open it is refused, and the row keeps its text."
        in _README
    )


def test_the_readme_says_ctrl_p_does_nothing_anywhere_in_the_view() -> None:
    assert (
        "`Ctrl+p` does nothing anywhere in the view, in the columns, over the panel of the keys "
        "and over the row at the bottom, and saves nothing." in _README
    )


def test_the_readme_no_longer_says_no_other_key_does_anything_while_it_is_open() -> None:
    assert "No other key does anything while it is open" not in _README


def test_the_readme_no_longer_says_ctrl_p_opens_the_command_palette() -> None:
    assert "opens the command palette of Textual" not in _README
