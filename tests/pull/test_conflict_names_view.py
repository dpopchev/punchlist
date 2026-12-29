"""The last line of a pull that meets a conflict names the three ways on: the view with its key, and
the two options of the pull."""

import pytest

from punchlist.pull import conflict_line

pytestmark = pytest.mark.command

_WAYS_ON = conflict_line(2).partition("since the last pull. ")[2]


def test_the_view_and_its_key_come_first() -> None:
    assert _WAYS_ON.startswith("Run punch and press c to choose for each, ")


def test_each_option_then_says_that_it_chooses_for_all() -> None:
    assert _WAYS_ON.endswith(
        "punch pull --mine to keep the version of this machine for all, or punch pull --theirs to "
        "take the version of Google for all."
    )
