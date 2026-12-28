"""The criterion of S-0043: stepping through the task list Full task of the demo with j, each step
leads on to the row drawn below it, and the done task, the last row, leads on to the task list
Empty instead of to a next task.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, on the demo that the
first run writes; the keys are pressed, the view is never started by main().
"""

import asyncio
from collections.abc import Sequence

import pytest
from textual.widgets import Static

from punchlist.config import get_settings
from punchlist.demo import demo_store
from punchlist.store import Store
from punchlist.sync import Sync
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_TO_TASKS = ["j", "j", "l"]
_TO_NEXT = [*_TO_TASKS, *["j"] * 9]
_TO_DONE = [*_TO_TASKS, *["j"] * 10]


def _selected_row(keys: Sequence[str]) -> str:
    """The notes of the row the column of the tasks selects after the keys are pressed."""
    saved: list[Store] = []

    async def drive() -> str:
        app = ViewApp(
            demo_store(),
            Sync.LOCAL_ONLY,
            saved.append,
            lambda: "new",
            after_done=get_settings().after_done,
        )
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            lines = str(app.query_one("#tasks", Static).render()).splitlines()
            marked = next(line for line in lines if line.startswith(">"))
            return marked[2:].lstrip()[4:]

    title = asyncio.run(drive())
    return next(t.notes for s in demo_store().lists for t in s.tasks if t.title == title)


@pytest.mark.xfail(strict=True, reason="S-0043: the notes of the demo are not yet changed")
class TestTheStepsOfFullTaskLeadOn:
    def test_the_step_above_the_done_task_leads_on_with_j_to_it(self) -> None:
        assert "Press j to go on to the done task below." in _selected_row(_TO_NEXT)

    def test_the_done_task_leads_to_empty_with_h_then_j(self) -> None:
        assert "Press h, then j until Empty is selected." in _selected_row(_TO_DONE)

    def test_the_done_task_does_not_say_it_leads_to_a_next_task(self) -> None:
        assert "next task" not in _selected_row(_TO_DONE)

    def test_the_step_that_leads_to_empty_no_longer_says_h_then_j(self) -> None:
        assert "Press h, then j" not in _selected_row(_TO_NEXT)
