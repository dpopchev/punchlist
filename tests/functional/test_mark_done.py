"""The criterion of S-0021: x marks the selected task done, or open again, and it holds after q.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept; never main(). The
data is invented. The first task list holds an open task, a hidden one, a completed one, and an
open one with a subtask; the second holds one task; the third holds none.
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

_UNTIL_X = pytest.mark.xfail(strict=True, reason="S-0021: x marks a task done")


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    *,
    hidden: bool = False,
    done: bool = False,
) -> Task:
    """An invented task; a completed one carries a completed time of Google."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, title, "", status, None, completed, "", parent, position, hidden, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                _task("a", "Alpha", "10"),
                _task("h", "Hotel hidden", "15", hidden=True),
                _task("b", "Bravo done", "20", done=True),
                _task("c", "Charlie", "30"),
                _task("c1", "Charlie sub", "10", "c"),
            ),
        ),
        StoredList(TaskList("l2", "Later", ""), (_task("e", "Echo", "1"),)),
        StoredList(TaskList("l3", "Cleared", ""), ()),
    )
)
_FIRST_FRAME = "> [ ] Alpha\n  [x] Bravo done\n  [ ] Charlie\n    [ ] Charlie sub"
_TO_ALPHA = ["l"]
_TO_BRAVO = ["l", "j"]
_TO_CHARLIE = ["l", "j", "j"]
_TO_CHARLIE_SUB = ["l", "j", "j", "j"]
_TO_CLEARED = ["j", "j"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns drawn and each store the save was given."""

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
            return _Seen(_text(app, "tasks"), _text(app, "detail"), tuple(saved))

    return asyncio.run(drive())


def _after_a_change(keys: Sequence[str]) -> _Seen:
    """What a scenario drew, or nothing drawn when its keys saved nothing.

    A key that changed nothing never passes for one that changed a task and left the rest alone.
    """
    seen = _scenario(keys)
    return seen if seen.saved else _Seen("", "", ())


def _last_saved(keys: Sequence[str], store: Store = _STORE) -> Store:
    """The last store the keys saved, the empty store when they saved none."""
    saved = _scenario(keys, store).saved
    return saved[-1] if saved else Store()


def _kept(keys: Sequence[str]) -> Store:
    """The store the keys left saved, as the file holds it; the store as it was if none was."""
    return (_STORE, *_scenario(keys).saved)[-1]


def _next_run(keys: Sequence[str], then: Sequence[str] = ()) -> _Seen:
    """What a new run over the store the keys left saved shows after the keys `then`."""
    return _scenario(then, _kept(keys))


def _tasks(store: Store) -> tuple[Task, ...]:
    """The tasks of the first task list of the store, none for the empty store."""
    return store.lists[0].tasks if store.lists else ()


def _task_of(store: Store, id: str) -> Task | None:
    """The task of that id in the first task list of the store, None when it is not there."""
    return next((task for task in _tasks(store) if task.id == id), None)


def _statuses(store: Store) -> dict[str, TaskStatus]:
    """The status of each task of the first task list, by id; none for the empty store."""
    return {task.id: task.status for task in _tasks(store)}


class TestXOnAnOpenTaskMarksItDone:
    @_UNTIL_X
    def test_its_row_reads_as_done(self) -> None:
        assert _scenario([*_TO_ALPHA, "x"]).tasks.splitlines()[0] == "> [x] Alpha"

    @_UNTIL_X
    def test_it_stays_the_selected_task(self) -> None:
        marked = [row for row in _scenario([*_TO_CHARLIE, "x"]).tasks.splitlines() if row[0] == ">"]
        assert marked == ["> [x] Charlie"]

    @_UNTIL_X
    def test_the_detail_gives_its_status_as_done(self) -> None:
        assert "Status: done" in _scenario([*_TO_ALPHA, "x"]).detail.splitlines()

    @_UNTIL_X
    def test_the_detail_is_still_its_own(self) -> None:
        assert _after_a_change([*_TO_CHARLIE, "x"]).detail.startswith("Title: Charlie")

    @_UNTIL_X
    def test_its_subtask_is_still_open(self) -> None:
        assert _after_a_change([*_TO_CHARLIE, "x"]).tasks.splitlines()[-1:] == [
            "    [ ] Charlie sub"
        ]

    @_UNTIL_X
    def test_a_subtask_is_marked_done_alone(self) -> None:
        assert _scenario([*_TO_CHARLIE_SUB, "x"]).tasks.splitlines()[2:] == [
            "  [ ] Charlie",
            ">   [x] Charlie sub",
        ]


class TestXOnACompletedTaskMakesItOpenAgain:
    @_UNTIL_X
    def test_its_row_reads_as_open(self) -> None:
        assert _scenario([*_TO_BRAVO, "x"]).tasks.splitlines()[1] == "> [ ] Bravo done"

    @_UNTIL_X
    def test_the_detail_gives_its_status_as_open(self) -> None:
        assert "Status: open" in _scenario([*_TO_BRAVO, "x"]).detail.splitlines()

    @_UNTIL_X
    def test_the_detail_no_longer_gives_a_completed_time(self) -> None:
        assert "completed" not in _scenario([*_TO_BRAVO, "x"]).detail

    @_UNTIL_X
    def test_x_twice_draws_the_tasks_as_they_were(self) -> None:
        assert _after_a_change([*_TO_ALPHA, "x", "x"]).tasks == _FIRST_FRAME


class TestTheChangeIsSavedAtOnce:
    @_UNTIL_X
    def test_each_x_is_saved_once(self) -> None:
        assert len(_scenario([*_TO_ALPHA, "x", "x"]).saved) == 2

    @_UNTIL_X
    def test_the_saved_task_is_completed(self) -> None:
        assert _statuses(_last_saved([*_TO_ALPHA, "x"])).get("a") is TaskStatus.COMPLETED

    @_UNTIL_X
    def test_the_saved_task_is_open_again(self) -> None:
        assert _statuses(_last_saved([*_TO_BRAVO, "x"])).get("b") is TaskStatus.NEEDS_ACTION

    @_UNTIL_X
    def test_a_task_reopened_holds_no_completed_time(self) -> None:
        assert getattr(_task_of(_last_saved([*_TO_BRAVO, "x"]), "b"), "completed", "") is None

    @_UNTIL_X
    def test_the_other_tasks_are_saved_as_they_were(self) -> None:
        saved = _tasks(_last_saved([*_TO_ALPHA, "x"]))
        assert [task for task in saved if task.id != "a"] == [
            task for task in _tasks(_STORE) if task.id != "a"
        ]

    @_UNTIL_X
    def test_the_hidden_task_between_is_saved_as_it_was(self) -> None:
        assert _task_of(_last_saved([*_TO_BRAVO, "x"]), "h") == _task_of(_STORE, "h")

    @_UNTIL_X
    def test_the_other_task_lists_are_saved_as_they_were(self) -> None:
        assert _last_saved([*_TO_ALPHA, "x"]).lists[1:] == _STORE.lists[1:]

    @_UNTIL_X
    def test_the_order_of_the_tasks_in_the_store_is_kept(self) -> None:
        saved = _tasks(_last_saved([*_TO_CHARLIE, "x"]))
        assert [task.id for task in saved] == [task.id for task in _tasks(_STORE)]


class TestTheChangeHoldsAfterQAndANewRun:
    @_UNTIL_X
    def test_a_new_run_shows_the_task_done(self) -> None:
        assert _next_run([*_TO_ALPHA, "x", "q"], _TO_ALPHA).tasks.splitlines()[0] == "> [x] Alpha"

    @_UNTIL_X
    def test_a_new_run_gives_the_status_done_in_the_detail(self) -> None:
        assert "Status: done" in _next_run([*_TO_ALPHA, "x", "q"], _TO_ALPHA).detail.splitlines()

    @_UNTIL_X
    def test_a_new_run_shows_the_task_open_again(self) -> None:
        assert _next_run([*_TO_BRAVO, "x", "q"], _TO_ALPHA).tasks.splitlines()[1] == (
            "  [ ] Bravo done"
        )

    @_UNTIL_X
    def test_x_in_a_new_run_saves_the_task_open_again(self) -> None:
        kept = _kept([*_TO_ALPHA, "x", "q"])
        assert _statuses(_last_saved([*_TO_ALPHA, "x"], kept)).get("a") is TaskStatus.NEEDS_ACTION

    @_UNTIL_X
    def test_leaving_the_view_saves_nothing_more(self) -> None:
        assert len(_scenario([*_TO_ALPHA, "x", "q"]).saved) == 1


class TestXChangesNothingOutsideTheTasks:
    """Held from the first Task: no key does it yet, and none may once x is bound."""

    def test_x_on_the_task_lists_saves_nothing(self) -> None:
        assert _scenario(["x"]).saved == ()

    def test_x_on_the_detail_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, "l", "x"]).saved == ()

    def test_x_on_the_detail_draws_the_same_tasks(self) -> None:
        assert _scenario([*_TO_ALPHA, "l", "x"]).tasks == _FIRST_FRAME

    def test_x_on_a_task_list_with_no_task_saves_nothing(self) -> None:
        assert _scenario([*_TO_CLEARED, "l", "x"]).saved == ()

    def test_x_on_the_task_lists_draws_the_same_tasks(self) -> None:
        assert _scenario(["x"]).tasks == _FIRST_FRAME

    def test_x_on_a_task_list_with_no_task_draws_no_task(self) -> None:
        assert _scenario([*_TO_CLEARED, "l", "x"]).tasks == ""
