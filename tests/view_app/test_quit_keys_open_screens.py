"""The quit keys while a screen stands over the view: the panel of the keys and the row of a title.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, with a fake save. The
keys are pressed one at a time and what is then seen is read: whether the app still runs, the
screens stacked, the text of the row at the bottom, and the return code the app left with. With the
panel of the keys open, ctrl+q leaves the app; with the row of a title open, ctrl+q is refused and q
types its letter into the row.
"""

import asyncio
from dataclasses import dataclass

import pytest
from textual.widgets import Input

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_task("a", "10"), _task("b", "20"))),
        StoredList(TaskList("l2", "Empty", ""), ()),
    )
)


@dataclass(frozen=True)
class _Seen:
    """Whether the app still runs after the keys, and if so the screens stacked and the row."""

    running: bool
    screens: int
    row: str | None


def _run(keys: list[str]) -> tuple[_Seen, int | None]:
    """Press each key in turn and read what is seen; then the return code the app left with."""

    async def drive() -> tuple[_Seen, int | None]:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "n1")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            running = app.is_running
            seen = _Seen(False, 0, None)
            if running:
                view = app.screen_stack[0]
                rows = [row.value for row in view.query("#title").results(Input) if row.display]
                seen = _Seen(True, len(app.screen_stack), rows[0] if rows else None)
        return seen, app.return_code

    return asyncio.run(drive())


class TestCtrlQWithThePanelOpen:
    def test_it_leaves_the_app(self) -> None:
        assert not _run(["question_mark", "ctrl+q"])[0].running

    def test_it_leaves_the_app_with_status_0(self) -> None:
        assert _run(["question_mark", "ctrl+q"])[1] == 0


class TestCtrlQWithNothingOpen:
    def test_it_leaves_the_app(self) -> None:
        assert not _run(["ctrl+q"])[0].running


class TestCtrlQWithTheRowOpen:
    def test_it_does_not_leave_the_app(self) -> None:
        assert _run(["o", "ctrl+q"])[0].running

    def test_it_keeps_the_row_open_and_empty(self) -> None:
        assert _run(["o", "ctrl+q"])[0].row == ""


class TestQWithTheRowOpen:
    def test_it_is_typed_into_the_row(self) -> None:
        assert _run(["o", "q"])[0].row == "q"

    def test_it_does_not_leave_the_app(self) -> None:
        assert _run(["o", "q"])[0].running
