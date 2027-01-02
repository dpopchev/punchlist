"""The lines of a push in the view: the keys under its question and the line while it sends."""

import pytest

from punchlist.sync import PushQuestion, question_keys, sending_line

pytestmark = pytest.mark.view

_ROW = 78  # the cells of the row under the columns in a terminal 80 wide
_EDGE = 72  # the cells the bottom edge of a panel gives its text there


def _asked(count: int) -> PushQuestion:
    """A question about that many changes."""
    return PushQuestion(("~ Alpha (Errands)",) * count)


@pytest.mark.parametrize(
    ("count", "scrolls", "keys"),
    [
        (1, False, "y sends 1 change, any other key sends nothing"),
        (3, False, "y sends 3 changes, any other key sends nothing"),
        (40, True, "y sends 40 changes, j and k scroll, any other key sends nothing"),
    ],
)
def test_the_keys_say_how_many_changes_y_sends(count: int, scrolls: bool, keys: str) -> None:
    assert question_keys(_asked(count), scrolls=scrolls) == keys


def test_the_keys_of_a_thousand_changes_fit_the_edge_of_the_panel() -> None:
    assert len(question_keys(_asked(1000), scrolls=True)) <= _EDGE


def test_the_line_while_it_sends_says_how_many() -> None:
    assert sending_line(_asked(3)) == (
        "Sending 3 changes to Google: moving goes on, no change is taken meanwhile."
    )


def test_the_line_while_it_sends_a_thousand_fits_a_terminal_80_wide() -> None:
    assert len(sending_line(_asked(1000))) <= _ROW
