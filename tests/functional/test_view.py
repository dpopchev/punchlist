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
from punchlist.sync import Sync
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
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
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


class TestJAndKMoveTheSelectionInTheFocusedColumnAndTheColumnsToItsRightFollow:
    def test_j_selects_the_next_task_list(self) -> None:
        assert _scenario(["j"]).lists == "  Trips\n> Errands\n  Nothing"

    def test_another_task_list_shows_its_tasks(self) -> None:
        assert _scenario(["j"]).tasks == "> [ ] Post letter"

    def test_another_task_list_shows_the_detail_of_its_first_task(self) -> None:
        assert _scenario(["j"]).detail == "Title: Post letter\nStatus: open"

    def test_k_selects_the_previous_task_list(self) -> None:
        assert _scenario(["j", "k"]).lists == "> Trips\n  Errands\n  Nothing"

    def test_j_on_the_tasks_selects_the_next_task(self) -> None:
        assert _scenario(["l", "j"]).tasks == (
            "  [ ] Plan trip\n>   [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_another_task_shows_its_detail(self) -> None:
        assert _scenario(["l", "j"]).detail == "Title: Book hotel\nStatus: open"

    def test_k_on_the_tasks_selects_the_previous_task(self) -> None:
        assert _scenario(["l", "j", "k"]).tasks == (
            "> [ ] Plan trip\n    [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_j_on_the_tasks_leaves_the_selected_task_list_alone(self) -> None:
        assert _scenario(["l", "j"]).lists == "> Trips\n  Errands\n  Nothing"


class TestLAndEnterMoveTheFocusRightAndHLeft:
    def test_l_focuses_the_tasks(self) -> None:
        assert _scenario(["l"]).focused == ("tasks",)

    def test_enter_focuses_the_tasks(self) -> None:
        assert _scenario(["enter"]).focused == ("tasks",)

    def test_l_twice_focuses_the_detail(self) -> None:
        assert _scenario(["l", "l"]).focused == ("detail",)

    def test_h_focuses_the_column_to_the_left(self) -> None:
        assert _scenario(["l", "l", "h"]).focused == ("tasks",)

    def test_the_selected_task_list_is_kept_when_the_focus_moves_back_and_forth(self) -> None:
        assert _scenario(["j", "l", "h"]).lists == "  Trips\n> Errands\n  Nothing"

    def test_the_selected_task_is_kept_when_the_focus_moves_back_and_forth(self) -> None:
        assert _scenario(["l", "j", "h", "l"]).tasks == (
            "  [ ] Plan trip\n>   [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_j_on_the_detail_scrolls_it_one_line(self) -> None:
        assert _scenario(["l", "l", "j"]).detail == (
            "Notes:\n  Book the hotel\n  Check the visa\nDue: 2026-12-31\nStatus: open\n"
            "Links:\n  Map: http://x.test/map"
        )

    def test_k_on_the_detail_scrolls_it_one_line_back(self) -> None:
        assert _scenario(["l", "l", "j", "k"]).detail == _scenario([]).detail

    def test_j_on_the_detail_leaves_the_selected_task_alone(self) -> None:
        assert _scenario(["l", "l", "j"]).tasks == _scenario([]).tasks

    def test_q_leaves_from_the_tasks_with_0(self) -> None:
        assert _scenario(["l", "q"]).return_code == 0

    def test_q_leaves_from_the_detail_with_0(self) -> None:
        assert _scenario(["l", "l", "q"]).return_code == 0


# j twice: the last task list, which holds no task.
_NONE = ("j", "j")


class TestATaskListWithNoTask:
    def test_the_middle_column_is_empty(self) -> None:
        assert _scenario(_NONE).tasks == ""

    def test_the_detail_is_empty(self) -> None:
        assert _scenario(_NONE).detail == ""

    def test_l_puts_the_focus_on_its_empty_tasks(self) -> None:
        assert _scenario([*_NONE, "l"]).focused == ("tasks",)

    def test_enter_puts_the_focus_on_its_empty_tasks(self) -> None:
        assert _scenario([*_NONE, "enter"]).focused == ("tasks",)

    def test_l_on_its_empty_tasks_leaves_the_focus_there(self) -> None:
        assert _scenario([*_NONE, "l", "l"]).focused == ("tasks",)

    def test_h_on_the_task_lists_does_nothing(self) -> None:
        assert _scenario(["h"]) == _scenario([])

    def test_l_on_the_detail_does_nothing(self) -> None:
        assert _scenario(["l", "l", "l"]).focused == ("detail",)

    def test_enter_on_the_detail_does_nothing(self) -> None:
        assert _scenario(["l", "l", "enter"]).focused == ("detail",)
