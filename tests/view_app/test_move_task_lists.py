"""The shell of the view keeps what the move of a task list gives, and says when the save fails."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), ()),
        StoredList(TaskList("l2", "Errands", ""), ()),
    )
)
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."


@dataclass(frozen=True)
class _Seen:
    """The lists column and the line under the columns, after the keys."""

    lists: str
    line: str


def _full_once(attempts: list[Store]) -> None:
    """A save whose first call fails, the disk being full, and whose later calls succeed."""
    attempts.append(_STORE)
    if len(attempts) == 1:
        raise OSError("disk full")


def _seen(keys: Sequence[str]) -> _Seen:
    """Run the app with a save that fails once, press the keys, and read the screen."""
    attempts: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: _full_once(attempts), lambda: "new")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _Seen(
                str(app.query_one("#lists", Static).render()),
                str(app.query_one("#sync", Static).render()),
            )

    return asyncio.run(drive())


class TestASaveThatFails:
    def test_the_line_under_the_columns_says_the_change_was_not_saved(self) -> None:
        assert _seen(["J"]).line == _UNSAVED_LINE

    def test_the_task_lists_stay_in_the_places_they_had(self) -> None:
        assert _seen(["J"]).lists == "> Trips\n  Errands"

    def test_the_view_is_not_left(self) -> None:
        assert _seen(["J", "j"]).lists == "  Trips\n> Errands"


class TestTheKeyAfterASaveThatFailed:
    def test_a_move_that_is_saved_gives_the_line_of_the_sync_back(self) -> None:
        assert _seen(["J", "J"]).line == _SYNC_LINE

    def test_a_move_that_is_saved_moves_the_task_list(self) -> None:
        assert _seen(["J", "J"]).lists == "  Errands\n> Trips"
