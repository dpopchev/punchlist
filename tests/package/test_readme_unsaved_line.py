"""The README says what the line under the columns says when a change cannot be saved.

The README is compared with its words joined by single spaces, so a line break of the Markdown
does not count.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the README of the checkout

_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


def test_the_readme_says_the_line_names_both_facts() -> None:
    assert (
        "When a change cannot be saved, that line says instead that the change was not saved and "
        "that the store is as it was" in _README
    )


def test_the_readme_says_the_cause_comes_after_them() -> None:
    assert "and then the cause the system gives" in _README


def test_the_readme_says_what_the_cut_takes() -> None:
    assert "so at 80 columns the cut takes from the cause alone" in _README
