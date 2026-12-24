"""Enter on a task list of the overview app opens the outline of its tasks, with no terminal."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.outline import NO_TASKS
from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.edge


def _task(id: str, position: str, *, parent: str | None = None, done: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(TaskList("l1", "Home", ""), (_task("a", "1"), _task("s", "1", parent="a"))),
        StoredList(TaskList("l2", "Work", ""), (_task("w", "1", done=True),)),
        StoredList(TaskList("l3", "Trips", ""), ()),
    )
)


@dataclass(frozen=True)
class Seen:
    """What a scenario left: the text of the screen in front, its screens, the return code."""

    text: str
    screens: int
    return_code: int | None


def _scenario(store: Store, keys: Sequence[str]) -> Seen:
    """Run the app over the store, press the keys, and return what the screen in front showed."""

    async def drive() -> Seen:
        app = OverviewApp(store)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            if app.return_code is None:
                text = "".join(str(s.render()) for s in app.screen.query(Static))
            else:
                text = ""
            screens = len(app.screen_stack)
        return Seen(text, screens, app.return_code)

    return asyncio.run(drive())


def test_enter_shows_the_tasks_of_the_selected_list() -> None:
    assert _scenario(_STORE, ["enter"]).text == "> [ ] a\n    [ ] s"


def test_j_then_enter_shows_the_tasks_of_the_second_list() -> None:
    assert _scenario(_STORE, ["j", "enter"]).text == "> [x] w"


def test_enter_on_the_empty_list_says_it_holds_none() -> None:
    assert _scenario(_STORE, ["j", "j", "enter"]).text == NO_TASKS


def test_j_in_the_tasks_moves_among_the_tasks() -> None:
    assert _scenario(_STORE, ["enter", "j"]).text == "  [ ] a\n>   [ ] s"


def test_h_returns_with_the_first_title_marked() -> None:
    assert _scenario(_STORE, ["enter", "h"]).text == "> Home\n  Work\n  Trips"


def test_the_selection_of_the_lists_is_kept_on_return() -> None:
    assert _scenario(_STORE, ["j", "enter", "h"]).text == "  Home\n> Work\n  Trips"


def test_j_in_the_tasks_leaves_the_selection_of_the_lists_alone() -> None:
    assert _scenario(_STORE, ["j", "enter", "j", "h"]).text == "  Home\n> Work\n  Trips"


def test_q_in_the_tasks_leaves_with_the_return_code_0() -> None:
    assert _scenario(_STORE, ["enter", "q"]).return_code == 0


def test_enter_over_an_empty_store_stays_on_the_first_screen() -> None:
    assert _scenario(Store(), ["enter"]).screens == 1
