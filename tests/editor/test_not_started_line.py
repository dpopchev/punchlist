"""The line that says an editor could not be started, within the row under the columns of a
terminal 80 wide: the name of the editor cut with the mark of a cut, the rest whole."""

import pytest

from punchlist.editor import not_started_line
from punchlist.view import ELLIPSIS

pytestmark = pytest.mark.edge

_REASON = "No such file or directory"
_RECORDED = "nonexistent-editor-s0027"


def test_a_short_name_is_said_whole() -> None:
    assert not_started_line("no-such-editor", _REASON) == (
        "The editor no-such-editor could not be started: No such file or directory."
    )


def test_the_recorded_name_is_cut_with_the_mark_of_a_cut() -> None:
    assert not_started_line(_RECORDED, _REASON) == (
        f"The editor nonexistent-edito{ELLIPSIS} could not be started: No such file or directory."
    )


def test_the_line_of_the_recorded_name_fits_in_78_characters() -> None:
    assert len(not_started_line(_RECORDED, _REASON)) <= 78


def test_a_name_so_long_that_only_the_mark_and_a_few_characters_stay() -> None:
    assert not_started_line("x" * 300, _REASON) == (
        f"The editor {'x' * 17}{ELLIPSIS} could not be started: No such file or directory."
    )


def test_the_words_could_not_be_started_and_the_reason_stay_whole() -> None:
    assert "could not be started: No such file or directory." in not_started_line(
        "x" * 300, _REASON
    )


def test_a_reason_too_long_is_cut_once_no_room_is_left_for_the_name() -> None:
    assert not_started_line("editor", "x" * 100) == (
        f"The editor {ELLIPSIS} could not be started: {'x' * 42}{ELLIPSIS}"
    )
