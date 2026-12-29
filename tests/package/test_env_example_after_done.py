"""The example environment file names PUNCHLIST_AFTER_DONE with its two values, as it names
PUNCHLIST_SHOW_COMPLETED.

The file is read as it is, its line breaks included, so each sentence is one line of it.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.edge  # reads the example environment file of the checkout

_TEXT = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")


def test_the_example_names_after_done_with_its_two_values() -> None:
    assert "# PUNCHLIST_AFTER_DONE is stay or follow:" in _TEXT


def test_the_example_says_where_the_selection_goes_after_x() -> None:
    assert "where the selection goes after x moves a task" in _TEXT


def test_the_example_says_the_shipped_value_of_after_done() -> None:
    assert "a task (shipped stay)" in _TEXT


def test_the_example_gives_after_done_as_an_override_line() -> None:
    assert "\n# PUNCHLIST_AFTER_DONE=follow\n" in _TEXT
