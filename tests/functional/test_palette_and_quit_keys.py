"""The criterion of S-0060: ctrl+p opens nothing in the view, and ctrl+q leaves the app from the
columns and from the panel of the keys, and is refused while the row of a title is open.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing the keys one at
a time, with a fake save that keeps what was saved; never main(). The data is invented: Errands
with Alpha and Bravo, and Cleared with no task. The three places are the columns, the panel of the
keys, opened with the key question mark, and the row of a title, opened with o. What is read after
the keys is the names of the screens stacked, whether the app still runs and its return code, the
text of the row at the bottom, the Input with the id title of the first screen, and the saves.

The tests that fail on main carry a strict xfail mark: the Task that stops the command palette of
Textual removes it, so the mark is left on no test once the criterion holds.
"""

import asyncio
from dataclasses import dataclass

import pytest
from textual.widgets import Input

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (_task("a", "Alpha", "10"), _task("b", "Bravo", "20")),
            ),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)

# The keys that open each place over the columns, pressed before the keys of a scenario.
_PLACES: dict[str, tuple[str, ...]] = {
    "columns": (),
    "panel": ("question_mark",),
    "row": ("o",),
}

_PALETTE_OPENS = pytest.mark.xfail(
    strict=True, reason="ctrl+p opens the command palette of Textual until S-0060 stops it"
)


@dataclass(frozen=True)
class _Seen:
    """The screens stacked before the keys and after them, whether the app still runs, its return
    code, the text of the row at the bottom while it runs, and how many saves were made."""

    before: tuple[str, ...]
    after: tuple[str, ...]
    running: bool
    return_code: int | None
    row: str | None
    saves: int


def _screens(app: ViewApp) -> tuple[str, ...]:
    """The class names of the screens stacked, the view first."""
    return tuple(type(screen).__name__ for screen in app.screen_stack)


def _run(place: str, keys: tuple[str, ...]) -> _Seen:
    """Open the place, press the keys in turn, and read what is seen and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            for key in _PLACES[place]:
                await pilot.press(key)
                await pilot.pause()
            before = _screens(app)
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            running = app.is_running
            after: tuple[str, ...] = ()
            row: str | None = None
            if running:
                after = _screens(app)
                title = app.screen_stack[0].query("#title").results(Input)
                rows = [item.value for item in title if item.display]
                row = rows[0] if rows else None
        return _Seen(before, after, running, app.return_code, row, len(saved))

    return asyncio.run(drive())


class TestCtrlPInColumns:
    @_PALETTE_OPENS
    def test_it_opens_no_screen(self) -> None:
        seen = _run("columns", ("ctrl+p",))
        assert seen.after == seen.before

    def test_it_saves_nothing(self) -> None:
        assert _run("columns", ("ctrl+p",)).saves == 0


class TestCtrlPWithThePanelOpen:
    @_PALETTE_OPENS
    def test_it_opens_no_screen(self) -> None:
        seen = _run("panel", ("ctrl+p",))
        assert seen.after == seen.before

    def test_it_saves_nothing(self) -> None:
        assert _run("panel", ("ctrl+p",)).saves == 0


class TestCtrlPWithTheRowOpen:
    @_PALETTE_OPENS
    def test_it_opens_no_screen(self) -> None:
        seen = _run("row", ("ctrl+p",))
        assert seen.after == seen.before

    def test_it_keeps_the_row_text(self) -> None:
        assert _run("row", ("b", "ctrl+p")).row == "b"

    def test_it_saves_nothing(self) -> None:
        assert _run("row", ("b", "ctrl+p")).saves == 0


class TestCtrlQInColumns:
    def test_it_leaves_the_app(self) -> None:
        assert not _run("columns", ("ctrl+q",)).running

    def test_it_leaves_the_app_with_status_0(self) -> None:
        assert _run("columns", ("ctrl+q",)).return_code == 0


class TestCtrlQWithThePanelOpen:
    def test_it_leaves_the_app(self) -> None:
        assert not _run("panel", ("ctrl+q",)).running

    def test_it_leaves_the_app_with_status_0(self) -> None:
        assert _run("panel", ("ctrl+q",)).return_code == 0


class TestCtrlQWithTheRowOpen:
    def test_it_does_not_leave_the_app(self) -> None:
        assert _run("row", ("ctrl+q",)).running

    def test_it_keeps_the_row_text(self) -> None:
        assert _run("row", ("b", "ctrl+q")).row == "b"
