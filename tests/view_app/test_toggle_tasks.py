"""The shell of the view keeps what x gives, and says when the save fails."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_task("a", "1"), _task("b", "2"))),))
_SYNC_LINE = "Local only: no sync is set up."
_UNSAVED_LINE = "The change could not be saved: disk full. The store is as it was."


@dataclass(frozen=True)
class _Seen:
    """The tasks column, the detail and the line under the columns, after the keys."""

    tasks: str
    detail: str
    line: str


def _seen(keys: Sequence[str], *, failing_saves: int = 0) -> _Seen:
    """Run the app with a save that fails the first `failing_saves` times, press the keys."""
    attempts: list[Store] = []

    def save(store: Store) -> None:
        attempts.append(store)
        if len(attempts) <= failing_saves:
            raise OSError("disk full")

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "new")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _Seen(
                str(app.query_one("#tasks", Static).render()),
                str(app.query_one("#detail", Static).render()),
                str(app.query_one("#sync", Static).render()),
            )

    return asyncio.run(drive())


class TestX:
    def test_it_marks_the_selected_task_done(self) -> None:
        assert _seen(["l", "x"]).tasks == "> [ ] b\n  [x] a"

    def test_it_gives_the_detail_the_status_done(self) -> None:
        assert "Status: done" in _seen(["l", "x", "j"]).detail.splitlines()

    def test_it_opens_the_task_again_at_the_second_press(self) -> None:
        assert _seen(["l", "x", "j", "x"]).tasks == "  [ ] a\n> [ ] b"

    def test_it_marks_the_task_it_is_on(self) -> None:
        assert _seen(["l", "j", "x"]).tasks == "  [ ] a\n> [x] b"

    def test_it_leaves_the_line_of_the_sync_as_it_was(self) -> None:
        assert _seen(["l", "x"]).line == _SYNC_LINE

    def test_with_the_focus_on_the_task_lists_it_changes_no_row(self) -> None:
        assert _seen(["x"]).tasks == "> [ ] a\n  [ ] b"


class TestASaveThatFails:
    def test_the_line_under_the_columns_says_the_change_was_not_saved(self) -> None:
        assert _seen(["l", "x"], failing_saves=1).line == _UNSAVED_LINE

    def test_the_task_stays_open(self) -> None:
        assert _seen(["l", "x"], failing_saves=1).tasks == "> [ ] a\n  [ ] b"

    def test_the_detail_keeps_the_status_open(self) -> None:
        assert "Status: open" in _seen(["l", "x"], failing_saves=1).detail.splitlines()


class TestXAfterASaveThatFailed:
    def test_an_x_that_is_saved_marks_the_task_done(self) -> None:
        assert _seen(["l", "x", "x"], failing_saves=1).tasks == "> [ ] b\n  [x] a"

    def test_an_x_that_is_saved_gives_the_line_of_the_sync_back(self) -> None:
        assert _seen(["l", "x", "x"], failing_saves=1).line == _SYNC_LINE
