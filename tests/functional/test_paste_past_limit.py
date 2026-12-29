"""The criterion of B-0022: a paste past the limit of a title leaves the text up to the limit.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, with a fake save that
keeps what was saved; never main(). A paste comes as one Paste event, as a bracketed paste of a
terminal gives it to the view. The data is invented: one task list with no task, and the focus on
the task lists. The two tests of the past-the-limit paste are marked xfail and strict until the row
cuts a paste; the last Task of the item takes the marks off.
"""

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

pytestmark = pytest.mark.functional

_STORE = Store((StoredList(TaskList("l1", "Errands", ""), ()),))
_XFAIL = pytest.mark.xfail(strict=True, reason="B-0022: a paste past the limit is refused whole")


def _paste_then(paste: str, then: Sequence[str] = ()) -> tuple[str, tuple[Store, ...]]:
    """Press o, paste the text in the row, read the row, press the keys then; return the row as it
    was read and what was saved."""
    saved: list[Store] = []

    async def drive() -> tuple[str, tuple[Store, ...]]:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("o")
            await pilot.pause()
            app.post_message(events.Paste(paste))
            await pilot.pause()
            row = app.query_one("#title", Input).value
            await pilot.press(*then)
            await pilot.pause()
            return row, tuple(saved)

    return asyncio.run(drive())


class TestAPasteOverTheLimit:
    @_XFAIL
    def test_the_row_holds_the_text_up_to_the_limit(self) -> None:
        assert len(_paste_then("a" * (TITLE_LIMIT + 6))[0]) == TITLE_LIMIT

    @_XFAIL
    def test_enter_saves_a_task_list_of_the_limit(self) -> None:
        saved = _paste_then("a" * (TITLE_LIMIT + 6), then=["enter"])[1]
        titles = [s.task_list.title for store in saved for s in store.lists]
        assert max((len(title) for title in titles), default=0) == TITLE_LIMIT

    def test_a_paste_within_the_limit_is_taken_whole(self) -> None:
        assert _paste_then("a" * 1000)[0] == "a" * 1000
