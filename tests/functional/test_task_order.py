"""The criterion of S-0015: a task is moved up or down inside its task list and keeps its place.

The view is driven through ViewApp with the test driver of Textual, pressing keys, with a fake
save that keeps what was saved; a new run starts from the last store kept; never main(). The data
is invented, so no test reaches Google, opens a browser or touches a file.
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

_UNTIL_THE_VIEW = pytest.mark.xfail(strict=True, reason="S-0015: J and K move a task")


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", parent, position, False, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (
                _task("a", "Plan trip", "1"),
                _task("a1", "Book hotel", "1", "a"),
                _task("a2", "Buy tickets", "2", "a"),
                _task("b", "Pack bags", "2"),
                _task("c", "Post letter", "3"),
            ),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "Pay rent", "1"),)),
    )
)
_FIRST_FRAME = (
    "> [ ] Plan trip\n    [ ] Book hotel\n    [ ] Buy tickets\n  [ ] Pack bags\n  [ ] Post letter"
)
_ERRANDS = "> Trips\n  Errands"
_TO_PLAN_TRIP = ["l"]
_TO_BOOK_HOTEL = ["l", "j"]
_TO_BUY_TICKETS = ["l", "j", "j"]
_TO_PACK_BAGS = ["l", "j", "j", "j"]
_TO_POST_LETTER = ["l", "j", "j", "j", "j"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns drawn and each store the save was given."""

    lists: str
    tasks: str
    detail: str
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            return _Seen(
                _text(app, "lists"), _text(app, "tasks"), _text(app, "detail"), tuple(saved)
            )

    return asyncio.run(drive())


def _after_a_move(keys: Sequence[str]) -> _Seen:
    """What a scenario drew, or nothing drawn when its keys saved nothing.

    A key that moved nothing never passes for one that moved a task and left the rest alone.
    """
    seen = _scenario(keys)
    return seen if seen.saved else _Seen("", "", "", ())


def _last_saved(keys: Sequence[str]) -> Store:
    """The last store the keys saved, the empty store when they saved none."""
    saved = _scenario(keys).saved
    return saved[-1] if saved else Store()


def _task_ids(store: Store, index: int) -> list[str]:
    """The ids of the tasks of the task list at `index`, none when the store has no such list."""
    return [task.id for task in store.lists[index].tasks] if index < len(store.lists) else []


def _kept(keys: Sequence[str]) -> Store:
    """The store the keys left saved, as the file holds it; the store as it was if none was."""
    return (_STORE, *_scenario(keys).saved)[-1]


def _next_run(keys: Sequence[str], then: Sequence[str] = ()) -> _Seen:
    """What a new run over the store the keys left saved shows after the keys `then`."""
    return _scenario(then, _kept(keys))


def _parents(store: Store) -> dict[str, str | None]:
    """The parent of each task of the store, by id."""
    return {task.id: task.parent for stored in store.lists for task in stored.tasks}


class TestJMovesTheSelectedTaskDown:
    @_UNTIL_THE_VIEW
    def test_a_task_goes_below_the_next_one_with_its_subtasks(self) -> None:
        assert _scenario([*_TO_PLAN_TRIP, "J"]).tasks == (
            "  [ ] Pack bags\n"
            "> [ ] Plan trip\n"
            "    [ ] Book hotel\n"
            "    [ ] Buy tickets\n"
            "  [ ] Post letter"
        )

    @_UNTIL_THE_VIEW
    def test_the_detail_is_still_its_own(self) -> None:
        assert _after_a_move([*_TO_PLAN_TRIP, "J"]).detail.startswith("Title: Plan trip")

    @_UNTIL_THE_VIEW
    def test_a_subtask_goes_below_the_next_subtask(self) -> None:
        assert _scenario([*_TO_BOOK_HOTEL, "J"]).tasks == (
            "  [ ] Plan trip\n"
            "    [ ] Buy tickets\n"
            ">   [ ] Book hotel\n"
            "  [ ] Pack bags\n"
            "  [ ] Post letter"
        )

    @_UNTIL_THE_VIEW
    def test_the_task_list_beside_it_is_the_same(self) -> None:
        assert _after_a_move([*_TO_PLAN_TRIP, "J"]).lists == _ERRANDS


class TestKMovesTheSelectedTaskUp:
    @_UNTIL_THE_VIEW
    def test_a_task_goes_above_the_one_before_with_its_subtasks(self) -> None:
        assert _scenario([*_TO_PACK_BAGS, "K"]).tasks == (
            "> [ ] Pack bags\n"
            "  [ ] Plan trip\n"
            "    [ ] Book hotel\n"
            "    [ ] Buy tickets\n"
            "  [ ] Post letter"
        )

    @_UNTIL_THE_VIEW
    def test_the_detail_is_still_its_own(self) -> None:
        assert _after_a_move([*_TO_PACK_BAGS, "K"]).detail.startswith("Title: Pack bags")

    @_UNTIL_THE_VIEW
    def test_k_after_j_puts_the_task_back(self) -> None:
        assert _last_saved([*_TO_PLAN_TRIP, "J", "K"]).lists[:1] == _STORE.lists[:1]


class TestTheOrderIsSavedAtOnce:
    @_UNTIL_THE_VIEW
    def test_each_move_is_saved(self) -> None:
        assert len(_scenario([*_TO_PLAN_TRIP, "J", "K"]).saved) == 2

    @_UNTIL_THE_VIEW
    def test_the_saved_store_draws_the_moved_order(self) -> None:
        assert _next_run([*_TO_PLAN_TRIP, "J"], _TO_PLAN_TRIP).tasks == (
            "> [ ] Pack bags\n"
            "  [ ] Plan trip\n"
            "    [ ] Book hotel\n"
            "    [ ] Buy tickets\n"
            "  [ ] Post letter"
        )

    @_UNTIL_THE_VIEW
    def test_the_other_task_list_is_saved_as_it_was(self) -> None:
        assert _last_saved([*_TO_PLAN_TRIP, "J"]).lists[1:] == _STORE.lists[1:]


class TestTheOrderHoldsAfterQAndANewRun:
    @_UNTIL_THE_VIEW
    def test_a_new_run_shows_the_moved_task_in_its_place(self) -> None:
        assert _next_run([*_TO_PLAN_TRIP, "J", "q"], _TO_PLAN_TRIP).tasks.splitlines()[:2] == [
            "> [ ] Pack bags",
            "  [ ] Plan trip",
        ]

    @_UNTIL_THE_VIEW
    def test_a_new_run_shows_the_moved_subtask_in_its_place(self) -> None:
        assert _next_run([*_TO_BOOK_HOTEL, "J", "q"], _TO_PLAN_TRIP).tasks.splitlines()[1:3] == [
            "    [ ] Buy tickets",
            "    [ ] Book hotel",
        ]

    @_UNTIL_THE_VIEW
    def test_a_new_run_shows_two_moves(self) -> None:
        assert _next_run([*_TO_PLAN_TRIP, "J", "J", "q"], _TO_PLAN_TRIP).tasks.splitlines()[0] == (
            "> [ ] Pack bags"
        )


class TestKOnTheFirstAndJOnTheLastChangeNothing:
    def test_k_on_the_first_task_draws_the_same_tasks(self) -> None:
        assert _scenario([*_TO_PLAN_TRIP, "K"]).tasks == _FIRST_FRAME

    def test_k_on_the_first_task_saves_nothing(self) -> None:
        assert _scenario([*_TO_PLAN_TRIP, "K"]).saved == ()

    def test_j_on_the_last_task_saves_nothing(self) -> None:
        assert _scenario([*_TO_POST_LETTER, "J"]).saved == ()

    def test_k_on_the_first_subtask_saves_nothing(self) -> None:
        assert _scenario([*_TO_BOOK_HOTEL, "K"]).saved == ()

    def test_j_on_the_last_subtask_saves_nothing(self) -> None:
        assert _scenario([*_TO_BUY_TICKETS, "J"]).saved == ()

    def test_j_on_the_last_subtask_draws_the_same_tasks(self) -> None:
        assert _scenario([*_TO_BUY_TICKETS, "J"]).tasks == _scenario(_TO_BUY_TICKETS).tasks


class TestATaskNeverLeavesItsParentOrItsTaskList:
    @_UNTIL_THE_VIEW
    def test_a_moved_subtask_keeps_its_parent(self) -> None:
        assert _parents(_last_saved([*_TO_BOOK_HOTEL, "J"])) == _parents(_STORE)

    @_UNTIL_THE_VIEW
    def test_a_moved_task_keeps_its_task_list(self) -> None:
        assert sorted(_task_ids(_last_saved([*_TO_PLAN_TRIP, "J"]), 0)) == [
            "a",
            "a1",
            "a2",
            "b",
            "c",
        ]

    @_UNTIL_THE_VIEW
    def test_a_moved_task_does_not_enter_the_other_task_list(self) -> None:
        assert _task_ids(_last_saved([*_TO_PLAN_TRIP, "J"]), 1) == ["e"]


class TestJAndKWithTheFocusOnTheDetailDoNothing:
    def test_j_on_the_detail_saves_nothing(self) -> None:
        assert _scenario([*_TO_PLAN_TRIP, "l", "J"]).saved == ()

    def test_k_on_the_detail_saves_nothing(self) -> None:
        assert _scenario([*_TO_PACK_BAGS, "l", "K"]).saved == ()

    def test_j_on_the_detail_draws_the_same_tasks(self) -> None:
        assert _scenario([*_TO_PLAN_TRIP, "l", "J"]).tasks == _FIRST_FRAME
