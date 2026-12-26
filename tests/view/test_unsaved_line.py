"""The line of the view under the columns when a change could not be saved."""

import pytest

from punchlist.store import StoreError
from punchlist.view import unsaved_line

pytestmark = pytest.mark.command


class TestTheLineOfASaveThatFailed:
    def test_it_says_why_and_that_the_store_is_as_it_was(self) -> None:
        assert unsaved_line(OSError("disk full")) == (
            "The change could not be saved: disk full. The store is as it was."
        )

    def test_it_says_the_same_of_a_store_that_is_refused(self) -> None:
        assert unsaved_line(StoreError("no store")) == (
            "The change could not be saved: no store. The store is as it was."
        )
