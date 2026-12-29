"""The row of a title takes a paste cut to the room the title has left: the text up to the limit."""

import asyncio
from collections.abc import Sequence

import pytest
from textual import events
from textual.widgets import Input

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task_list import TaskList
from punchlist.view import TITLE_LIMIT
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_STORE = Store((StoredList(TaskList("l1", "Trips", ""), ()),))


def _row_after(keys: Sequence[str], paste: str) -> str:
    """Press the keys, give the view the paste as one Paste event, and read the value of the row."""

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda stored: None, lambda: "n1")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            app.post_message(events.Paste(paste))
            await pilot.pause()
            return app.query_one("#title", Input).value

    return asyncio.run(drive())


class TestAPasteIntoAnEmptyRow:
    def test_a_paste_past_the_limit_fills_the_row_to_the_limit(self) -> None:
        assert len(_row_after(["o"], "a" * (TITLE_LIMIT + 6))) == TITLE_LIMIT

    def test_the_text_kept_is_the_start_of_the_paste(self) -> None:
        assert _row_after(["o"], "x" * 1000 + "y" * 30) == "x" * 1000 + "y" * 24

    def test_a_paste_within_the_limit_is_taken_whole(self) -> None:
        assert _row_after(["o"], "z" * TITLE_LIMIT) == "z" * TITLE_LIMIT

    def test_only_the_first_line_of_a_paste_is_taken(self) -> None:
        assert _row_after(["o"], "one\ntwo") == "one"


class TestAPasteIntoARowThatHoldsText:
    def test_the_room_left_is_taken_at_the_end(self) -> None:
        assert _row_after(["i"], "p" * TITLE_LIMIT) == "Trips" + "p" * (TITLE_LIMIT - 5)

    def test_the_room_left_is_taken_at_the_cursor(self) -> None:
        assert _row_after(["i", "home"], "p" * TITLE_LIMIT) == "p" * (TITLE_LIMIT - 5) + "Trips"

    def test_a_selection_is_replaced_and_its_room_is_counted(self) -> None:
        assert _row_after(["i", "shift+home"], "p" * TITLE_LIMIT) == "p" * TITLE_LIMIT
