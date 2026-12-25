"""The criterion of S-0020: a task that Google marks hidden is not shown in the view.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved, never main(); the data is invented. The first task list holds
an open task, a hidden one, a task with a visible and a hidden subtask, a completed task, and a
hidden task with a visible subtask; the second holds hidden tasks alone.
"""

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

pytestmark = pytest.mark.functional

_UNTIL_HIDING = pytest.mark.xfail(strict=True, reason="S-0020: a hidden task is not shown")


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    *,
    hidden: bool = False,
    done: bool = False,
) -> Task:
    """An invented task."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", parent, position, hidden, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                _task("a", "Alpha", "10"),
                _task("b", "Bravo hidden", "20", hidden=True),
                _task("c", "Charlie", "30"),
                _task("c1", "Charlie sub", "10", "c"),
                _task("c2", "Charlie hidden sub", "20", "c", hidden=True),
                _task("d", "Delta done", "40", done=True),
                _task("h", "Hotel hidden", "50", hidden=True),
                _task("h1", "Hotel child", "45", "h"),
            ),
        ),
        StoredList(
            TaskList("l2", "Cleared", ""),
            (
                _task("x", "Xray hidden", "1", hidden=True),
                _task("y", "Yankee hidden", "2", hidden=True),
            ),
        ),
    )
)
_TO_ALPHA = ["l"]
_TO_CHARLIE = ["l", "j"]
_TO_HOTEL_CHILD = ["l", "j", "j", "j", "j"]
_TO_CLEARED = ["j"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns drawn, the bottom edge and each store the save got."""

    tasks: str
    detail: str
    bottom: str
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            edge = app.query_one("#frame").border_subtitle
            return _Seen(
                _text(app, "tasks"),
                _text(app, "detail"),
                "" if edge is None else str(edge),
                tuple(saved),
            )

    return asyncio.run(drive())


def _last_saved(keys: Sequence[str]) -> Store:
    """The last store the keys saved, the empty store when they saved none."""
    saved = _scenario(keys).saved
    return saved[-1] if saved else Store()


def _hidden(store: Store) -> list[Task]:
    """The hidden tasks of the first task list of the store, in the order the tuple keeps."""
    return [task for task in store.lists[0].tasks if task.hidden] if store.lists else []


def _positions(store: Store) -> dict[str, str]:
    """The position of each task of the first task list, by id; none for the empty store."""
    return {task.id: task.position for task in store.lists[0].tasks} if store.lists else {}


def _list_ids(store: Store) -> list[str]:
    """The ids of the task lists of the store, in order."""
    return [stored.task_list.id for stored in store.lists]


class TestTheColumnOfTheTasksDoesNotShowAHiddenTask:
    @_UNTIL_HIDING
    def test_the_column_holds_the_tasks_that_are_shown_by_position(self) -> None:
        assert _scenario(_TO_ALPHA).tasks == (
            "> [ ] Alpha\n  [ ] Charlie\n    [ ] Charlie sub\n  [x] Delta done\n  [ ] Hotel child"
        )

    @_UNTIL_HIDING
    def test_no_hidden_title_is_in_the_column(self) -> None:
        assert "hidden" not in _scenario(_TO_ALPHA).tasks

    @_UNTIL_HIDING
    def test_a_visible_subtask_of_a_hidden_task_stands_at_the_top_level(self) -> None:
        assert _scenario(_TO_ALPHA).tasks.splitlines()[-1] == "  [ ] Hotel child"


class TestTheDetailAndTheBottomEdgeAreOfAShownTask:
    @_UNTIL_HIDING
    def test_the_second_row_has_the_detail_of_the_next_shown_task(self) -> None:
        assert _scenario(_TO_CHARLIE).detail.startswith("Title: Charlie")

    @_UNTIL_HIDING
    def test_the_second_row_has_the_title_of_the_next_shown_task_on_the_edge(self) -> None:
        assert _scenario(_TO_CHARLIE).bottom == "Charlie"

    @_UNTIL_HIDING
    def test_the_last_row_has_the_detail_of_the_visible_subtask_of_a_hidden_task(self) -> None:
        assert _scenario(_TO_HOTEL_CHILD).detail.startswith("Title: Hotel child")


class TestJAndKPassAHiddenTask:
    @_UNTIL_HIDING
    def test_one_j_exchanges_the_task_with_the_next_shown_one(self) -> None:
        assert _scenario([*_TO_ALPHA, "J"]).tasks == (
            "  [ ] Charlie\n    [ ] Charlie sub\n> [ ] Alpha\n  [x] Delta done\n  [ ] Hotel child"
        )

    @_UNTIL_HIDING
    def test_one_k_exchanges_the_task_with_the_previous_shown_one(self) -> None:
        assert _scenario([*_TO_CHARLIE, "K"]).tasks.splitlines()[0] == "> [ ] Charlie"

    @_UNTIL_HIDING
    def test_the_hidden_task_between_keeps_its_position_after_a_move(self) -> None:
        assert _positions(_last_saved([*_TO_ALPHA, "J"]))["b"] == "20"

    @_UNTIL_HIDING
    def test_the_two_exchanged_tasks_are_the_only_positions_that_change(self) -> None:
        moved = _positions(_last_saved([*_TO_ALPHA, "J"]))
        before = _positions(_STORE)
        assert {id for id in before if moved.get(id) != before[id]} == {"a", "c"}


class TestAHiddenTaskIsKept:
    @_UNTIL_HIDING
    def test_every_hidden_task_is_as_it_was_after_a_move(self) -> None:
        assert _hidden(_last_saved([*_TO_ALPHA, "J"])) == _hidden(_STORE)

    def test_no_task_is_lost_by_a_move(self) -> None:
        saved = _last_saved([*_TO_ALPHA, "J"])
        assert [task.id for task in saved.lists[0].tasks] == [t.id for t in _STORE.lists[0].tasks]

    def test_leaving_the_view_saves_nothing(self) -> None:
        assert _scenario([*_TO_CHARLIE, "q"]).saved == ()


class TestATaskListOfHiddenTasksReadsAsOneWithNoTask:
    @_UNTIL_HIDING
    def test_its_column_of_the_tasks_is_empty(self) -> None:
        assert _scenario(_TO_CLEARED).tasks == ""

    @_UNTIL_HIDING
    def test_its_bottom_edge_is_bare(self) -> None:
        assert _scenario(_TO_CLEARED).bottom == ""

    @_UNTIL_HIDING
    def test_l_does_nothing_there_so_a_k_still_moves_the_task_list(self) -> None:
        assert _list_ids(_last_saved([*_TO_CLEARED, "l", "K"])) == ["l2", "l1"]


class TestWhatTheViewAlreadyKeeps:
    """Held from the first Task: they pass on the view as it is, and must still pass."""

    def test_a_completed_task_is_marked_as_done(self) -> None:
        assert "  [x] Delta done" in _scenario(_TO_ALPHA).tasks.splitlines()

    def test_the_first_row_has_the_detail_of_the_first_task(self) -> None:
        assert _scenario(_TO_ALPHA).detail.startswith("Title: Alpha")

    def test_the_first_row_has_the_title_of_the_first_task_on_the_edge(self) -> None:
        assert _scenario(_TO_ALPHA).bottom == "Alpha"
