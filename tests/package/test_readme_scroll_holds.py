"""The README says when a scroll of the detail holds and what ends it.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_a_scroll_holds_while_a_key_with_no_action_is_pressed() -> None:
    assert (
        "A scroll holds while a key with no action is pressed, such as `z`, `Escape` or a lone "
        "`d`, and ends with the first key that acts:"
    ) in _README


def test_the_readme_says_x_and_j_end_a_scroll_too() -> None:
    assert "`x` and `J` end it too and bring the selected field into view" in _README


def test_the_readme_no_longer_says_another_key_ends_a_scroll() -> None:
    assert "A scroll holds until another key is pressed" not in _README
