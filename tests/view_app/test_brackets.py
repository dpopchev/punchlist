"""The view shows a title, a task and a note with square brackets whole, as they are stored."""

import asyncio

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.edge

_TASK = Task(
    "t1",
    "[x] Plan [b]bold[/b]",
    "[link=https://example.invalid]note[/link]",
    TaskStatus.NEEDS_ACTION,
    None,
    None,
    "",
    None,
    "1",
    False,
    (),
)
_STORE = Store((StoredList(TaskList("l1", "[bold]Home[/bold]", ""), (_TASK,)),))


def _shown(column: str) -> str:
    """Run the app over the invented store in 110 by 24 and return the text of one column."""

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(110, 24)) as pilot:
            await pilot.pause()
            return str(app.query_one(f"#{column}", Static).render())

    return asyncio.run(drive())


def test_a_style_pair_in_the_title_of_a_task_list_is_shown_whole() -> None:
    assert _shown("lists") == "> [bold]Home[/bold]"


def test_a_done_mark_and_a_style_pair_in_the_title_of_a_task_are_shown_whole() -> None:
    assert _shown("tasks") == "> [ ] [x] Plan [b]bold[/b]"


def test_a_link_in_the_notes_of_a_task_is_shown_whole() -> None:
    rows = "".join(row.strip() for row in _shown("detail").splitlines())
    assert "[link=https://example.invalid]note[/link]" in rows
