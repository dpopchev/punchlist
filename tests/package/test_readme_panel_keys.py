"""The README says which keys still act while the panel of the keys is over the view.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count. No other key of the view acts while the panel is open, but ctrl+q leaves the app
and ctrl+p opens the command palette of Textual over the panel.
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
        "app and `Ctrl+p` opens the command palette of Textual: an arrow key, `x`, `d`, `u`, `o`, "
        "`J` and the rest move nothing, change nothing and save nothing." in _README
    )


def test_the_readme_no_longer_says_no_other_key_does_anything_while_it_is_open() -> None:
    assert "No other key does anything while it is open" not in _README
