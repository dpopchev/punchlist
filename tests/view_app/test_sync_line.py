"""The view draws one line that says which sync is set up, under its three columns."""

import asyncio
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_STORE = Store((StoredList(TaskList("l1", "Home", ""), ()),))


@dataclass(frozen=True)
class _Drawn:
    """The text and the place of the sync line, and the bottom of the lists column."""

    text: str
    top: int
    height: int
    lists_bottom: int


def _drawn(store: Store, sync: Sync) -> _Drawn:
    """Run the app over the store and the sync and read the sync line from the screen."""

    async def drive() -> _Drawn:
        app = ViewApp(store, sync, lambda store: None, lambda: "new")
        async with app.run_test() as pilot:
            await pilot.pause()
            line = app.query_one("#sync", Static)
            lists = app.query_one("#lists", Static)
            return _Drawn(
                str(line.render()), line.region.y, line.region.height, lists.region.bottom
            )

    return asyncio.run(drive())


class TestWithNoSync:
    def test_the_line_says_local_only_and_no_sync_is_set_up(self) -> None:
        assert _drawn(_STORE, Sync.LOCAL_ONLY).text == "Local only: no sync is set up."


class TestWithGoogleTasks:
    def test_the_line_names_google_tasks_as_the_sync(self) -> None:
        assert _drawn(_STORE, Sync.GOOGLE_TASKS).text == "Sync: Google Tasks."


class TestTheLineSitsUnderTheColumns:
    def test_it_starts_where_the_columns_end(self) -> None:
        drawn = _drawn(_STORE, Sync.LOCAL_ONLY)
        assert drawn.top >= drawn.lists_bottom

    def test_it_is_one_row_high(self) -> None:
        assert _drawn(_STORE, Sync.LOCAL_ONLY).height == 1


class TestWithAnEmptyStore:
    def test_the_line_is_drawn_all_the_same(self) -> None:
        assert _drawn(Store(), Sync.LOCAL_ONLY).text == "Local only: no sync is set up."
