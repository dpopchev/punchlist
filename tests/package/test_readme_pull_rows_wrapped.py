"""The README says how a pull prints a value of a conflict that is too long for its row: wrapped
under its first row, where the header of a block alone is cut (B-0032#2).

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_a_longer_value_is_wrapped_under_its_first_row() -> None:
    assert (
        "a value too long for its row is wrapped under its first row, so both versions are read "
        "whole" in _README
    )


def test_the_readme_says_the_header_of_a_block_is_still_cut() -> None:
    assert "a longer header of a block is cut with `\u2026`" in _README


def test_the_readme_no_longer_says_a_longer_value_is_cut() -> None:
    assert "a longer value cut with" not in _README
