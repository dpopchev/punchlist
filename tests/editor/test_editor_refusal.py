"""The refusal of the editor: the line that says why no editor can be started from its command,
None when one can, asked before the terminal is given to the editor."""

import pytest

from punchlist.editor import NO_EDITOR_LINE, editor_refusal

pytestmark = pytest.mark.edge


def test_refusal_of_an_empty_command_is_the_no_editor_line() -> None:
    assert editor_refusal("") == NO_EDITOR_LINE


def test_refusal_of_a_command_of_spaces_is_the_no_editor_line() -> None:
    assert editor_refusal("   ") == NO_EDITOR_LINE


def test_refusal_of_an_unclosed_quote_says_it_cannot_be_split() -> None:
    assert (editor_refusal('vi "') or "").startswith("The variable EDITOR cannot be split")


def test_refusal_of_a_set_editor_is_none() -> None:
    assert editor_refusal("vi -n") is None
