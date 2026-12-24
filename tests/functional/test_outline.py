"""The criterion of S-0008: Enter on a task list shows its tasks in their order.

Through OverviewApp with the test driver of Textual, never main(); the data is invented, so no
test reaches Google or opens a browser.
"""

import asyncio
from collections.abc import Sequence

import pytest
from textual.widgets import Static

from punchlist.outline import NO_TASKS
from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(
    id: str, title: str, position: str, *, parent: str | None = None, done: bool = False
) -> Task:
    """An invented task."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Mixed", ""),
            (
                _task("b", "Buy milk", "2"),
                _task("d", "Pay rent", "3", done=True),
                _task("s", "Book hotel", "1", parent="a"),
                _task("a", "Plan trip", "1"),
            ),
        ),
        StoredList(TaskList("l2", "Nothing", ""), ()),
    )
)


def _shown(keys: Sequence[str]) -> str:
    """Open the view of the store, press the keys, and return the text of the screen in front."""

    async def drive() -> str:
        app = OverviewApp(_STORE)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return "".join(str(s.render()) for s in app.screen.query(Static))

    return asyncio.run(drive())


class TestTheTasksAreShownInTheOrderOfTheirPosition:
    def test_the_tasks_by_position_the_subtask_under_its_parent_the_done_one_marked(self) -> None:
        assert _shown(["enter"]) == (
            "> [ ] Plan trip\n    [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )


class TestJAndKMoveTheSelectionAndHReturns:
    def test_j_moves_the_selection_to_the_subtask(self) -> None:
        assert _shown(["enter", "j"]) == (
            "  [ ] Plan trip\n>   [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_j_then_k_returns_the_selection_to_the_first_task(self) -> None:
        assert _shown(["enter", "j", "k"]) == (
            "> [ ] Plan trip\n    [ ] Book hotel\n  [ ] Buy milk\n  [x] Pay rent"
        )

    def test_h_returns_to_the_task_lists(self) -> None:
        assert _shown(["enter", "h"]) == "> Mixed\n  Nothing"


class TestATaskListWithNoTaskSaysSo:
    def test_the_line_says_the_task_list_holds_none(self) -> None:
        assert _shown(["j", "enter"]) == NO_TASKS
