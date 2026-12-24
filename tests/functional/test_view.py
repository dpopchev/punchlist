"""The criterion of S-0012: the view of punch shows the task lists, the tasks and the detail in
three columns moved by h, j, k and l.

Through ViewApp with the test driver of Textual, pressing keys, never main(); the data is
invented, so no test reaches Google or opens a browser.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional


def _task(
    id: str,
    title: str,
    position: str,
    *,
    notes: str = "",
    due: str | None = None,
    parent: str | None = None,
    done: bool = False,
    links: tuple[Link, ...] = (),
) -> Task:
    """An invented task."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, title, notes, status, due, None, "", parent, position, False, links)


_PLAN = _task(
    "a",
    "Plan trip",
    "1",
    notes="Book the hotel\nCheck the visa",
    due="2026-12-31T00:00:00.000Z",
    links=(Link("email", "Map", "http://x.test/map"),),
)

_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (
                _task("b", "Buy milk", "2"),
                _task("d", "Pay rent", "3", done=True),
                _task("s", "Book hotel", "1", parent="a"),
                _PLAN,
            ),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "Post letter", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the text of each column, the focused one and the return code."""

    lists: str
    tasks: str
    detail: str
    focused: tuple[str | None, ...]
    return_code: int | None


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what the columns showed."""

    async def drive() -> _Seen:
        app = ViewApp(_STORE)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            if app.return_code is not None:
                return _Seen("", "", "", (), app.return_code)
            focused = tuple(widget.id for widget in app.query(".focused"))
            return _Seen(
                _text(app, "lists"), _text(app, "tasks"), _text(app, "detail"), focused, None
            )

    return asyncio.run(drive())


class TestTheThreeColumnsAreShownFromTheFirstFrame:
    def test_the_task_lists_are_on_the_left_the_first_one_selected(self) -> None:
        assert _scenario([]).lists == "> Trips\n  Errands\n  Nothing"

    def test_the_tasks_are_in_the_middle_in_their_order_with_their_marks(self) -> None:
        assert _scenario([]).tasks == (
            "> [ ] Plan trip\n    [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_the_detail_of_the_first_task_is_on_the_right_with_its_fields(self) -> None:
        assert _scenario([]).detail == (
            "Title: Plan trip\nNotes:\n  Book the hotel\n  Check the visa\nDue: 2026-12-31\n"
            "Status: open\nLinks:\n  Map: http://x.test/map"
        )

    def test_the_focus_is_on_the_task_lists(self) -> None:
        assert _scenario([]).focused == ("lists",)

    def test_q_leaves_the_view_with_0(self) -> None:
        assert _scenario(["q"]).return_code == 0
