"""The criterion of S-0028: > makes a task a subtask, < a top-level task again, saved at once.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved; a new run starts from the last store kept, as its text reads
back; never main(). The data is invented. The first store holds Errands with Alpha, Bravo and
Charlie, three top-level tasks, and has a base, as a store a pull left; the second holds Alpha,
Bravo with one subtask, and Charlie, with a hidden task and a task list of one task beside them.
The bottom row is the Input with the id `title`.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import count

import pytest
from textual.widgets import Input, Static

from punchlist.pull import pull_refusal
from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
)
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_NESTED = pytest.mark.xfail(strict=True, reason="S-0028: > and < change nothing yet")


def _task(
    id: str, title: str, position: str, parent: str | None = None, *, hidden: bool = False
) -> Task:
    """An invented open task."""
    return Task(
        id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ()
    )


def _stored(*tasks: Task) -> Store:
    """A store as a pull leaves it: the task list Errands with the tasks and a base, and a second
    task list of one task."""
    return pulled_store(
        Store(),
        Store(
            (
                StoredList(TaskList("l1", "Errands", ""), tasks),
                StoredList(TaskList("l2", "Other", ""), (_task("o", "Other one", "10"),)),
            )
        ),
    )


_STORE = _stored(_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
# Bravo holds Bravo one; the hidden task stands between Bravo and Charlie.
_TREE = _stored(
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20"),
    _task("b1", "Bravo one", "10", "b"),
    _task("h", "Hidden", "25", hidden=True),
    _task("c", "Charlie", "30"),
)
_FIRST_FRAME = "> [ ] Alpha\n  [ ] Bravo\n  [ ] Charlie"
_SYNC_LINE = "Local only: no sync is set up."
_IN = "greater_than_sign"
_OUT = "less_than_sign"
_TO_ALPHA = ["l"]
_TO_BRAVO = ["l", "j"]
_TO_CHARLIE = ["l", "j", "j"]
_TREE_TO_BRAVO_ONE = ["l", "j", "j"]
_TREE_TO_CHARLIE = ["l", "j", "j", "j"]
_U = ["u"]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the columns, the line under them, the focused column, the bottom row
    and the saves."""

    tasks: str
    detail: str
    line: str
    focused: str
    title: str | None
    saved: tuple[Store, ...]


def _text(app: ViewApp, column: str) -> str:
    """The text one column of the view shows."""
    return str(app.query_one(f"#{column}", Static).render())


def _scenario(keys: Sequence[str], store: Store = _STORE) -> _Seen:
    """Open the view of the store, press the keys, and return what was drawn and saved."""
    saved: list[Store] = []
    numbers = count(1)

    async def drive() -> _Seen:
        app = ViewApp(store, Sync.LOCAL_ONLY, saved.append, lambda: f"n{next(numbers)}")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows = [row for row in app.query("#title").results(Input) if row.display]
            focused = [
                column
                for column in ("lists", "tasks", "detail")
                if app.query_one(f"#{column}").has_class("focused")
            ]
            return _Seen(
                _text(app, "tasks"),
                _text(app, "detail"),
                _text(app, "sync"),
                focused[0],
                rows[0].value if rows else None,
                tuple(saved),
            )

    return asyncio.run(drive())


def _last_saved(seen: _Seen) -> Store:
    """The last store saved; a scenario that saved nothing has none, which is no store to read."""
    return seen.saved[-1]


def _kept(seen: _Seen) -> Store:
    """The store the scenario left saved, as the file holds it and reads back."""
    return store_from_text(store_to_text(_last_saved(seen)))


def _marked_row(seen: _Seen) -> str:
    """The row marked in the tasks with its indent, none for no row marked."""
    rows = [row for row in seen.tasks.splitlines() if row.startswith(">")]
    return rows[0] if rows else ""


def _parents(store: Store) -> dict[str, str | None]:
    """The parent of each task of the first task list, by id."""
    return {task.id: task.parent for task in store.lists[0].tasks}


class TestGreaterThanOnAThirdTask:
    @_NOT_NESTED
    def test_the_task_is_a_subtask_of_the_task_above_it(self) -> None:
        tasks = _scenario([*_TO_BRAVO, _IN]).tasks
        assert tasks == "  [ ] Alpha\n>   [ ] Bravo\n  [ ] Charlie"

    @_NOT_NESTED
    def test_the_task_stays_selected_in_its_new_row(self) -> None:
        assert _marked_row(_scenario([*_TO_BRAVO, _IN])) == ">   [ ] Bravo"

    def test_the_detail_shows_the_task(self) -> None:
        assert _scenario([*_TO_BRAVO, _IN]).detail.startswith("Title: Bravo")

    @_NOT_NESTED
    def test_the_change_is_saved_once_at_once(self) -> None:
        assert len(_scenario([*_TO_BRAVO, _IN]).saved) == 1

    @_NOT_NESTED
    def test_the_saved_store_names_the_task_above_as_its_parent(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN]))
        assert _parents(saved) == {"a": None, "b": "a", "c": None}

    def test_the_focus_stays_on_the_tasks(self) -> None:
        assert _scenario([*_TO_BRAVO, _IN]).focused == "tasks"

    def test_the_line_of_the_sync_stays(self) -> None:
        assert _scenario([*_TO_BRAVO, _IN]).line == _SYNC_LINE

    @_NOT_NESTED
    def test_a_second_task_is_the_last_subtask(self) -> None:
        tasks = _scenario([*_TO_BRAVO, _IN, "j", _IN]).tasks
        assert tasks == "  [ ] Alpha\n    [ ] Bravo\n>   [ ] Charlie"

    @_NOT_NESTED
    def test_a_second_task_comes_after_the_first_by_position(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN, "j", _IN]))
        positions = {task.id: task.position for task in saved.lists[0].tasks}
        assert positions["b"] < positions["c"]

    @_NOT_NESTED
    def test_the_task_above_is_the_top_level_one_when_a_subtask_stands_between(self) -> None:
        tasks = _scenario([*_TREE_TO_CHARLIE, _IN], _TREE).tasks
        assert tasks == "  [ ] Alpha\n  [ ] Bravo\n    [ ] Bravo one\n>   [ ] Charlie"

    @_NOT_NESTED
    def test_the_last_subtask_of_a_task_with_one_comes_after_it(self) -> None:
        saved = _last_saved(_scenario([*_TREE_TO_CHARLIE, _IN], _TREE))
        positions = {task.id: task.position for task in saved.lists[0].tasks}
        assert positions["b1"] < positions["c"]

    @_NOT_NESTED
    def test_the_hidden_task_is_not_the_task_above(self) -> None:
        saved = _last_saved(_scenario([*_TREE_TO_CHARLIE, _IN], _TREE))
        assert _parents(saved)["c"] == "b"


class TestLessThanOnASubtask:
    @_NOT_NESTED
    def test_the_subtask_is_a_top_level_task_below_its_former_parent(self) -> None:
        tasks = _scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE).tasks
        assert tasks == "  [ ] Alpha\n  [ ] Bravo\n> [ ] Bravo one\n  [ ] Charlie"

    @_NOT_NESTED
    def test_the_task_stays_selected_in_its_new_row(self) -> None:
        assert _marked_row(_scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE)) == "> [ ] Bravo one"

    @_NOT_NESTED
    def test_the_change_is_saved_once_at_once(self) -> None:
        assert len(_scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE).saved) == 1

    @_NOT_NESTED
    def test_the_saved_store_names_no_parent(self) -> None:
        saved = _last_saved(_scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE))
        assert _parents(saved)["b1"] is None

    def test_greater_than_then_less_than_puts_the_task_back_in_its_row(self) -> None:
        tasks = _scenario([*_TO_BRAVO, _IN, _OUT]).tasks
        assert tasks == "  [ ] Alpha\n> [ ] Bravo\n  [ ] Charlie"

    @_NOT_NESTED
    def test_a_task_made_top_level_below_its_parent_stays_above_the_next_task(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN, _OUT]))
        positions = {task.id: task.position for task in saved.lists[0].tasks}
        assert positions["a"] < positions["b"] < positions["c"]


class TestNothingToChange:
    def test_greater_than_on_the_first_task_saves_nothing(self) -> None:
        assert _scenario([*_TO_ALPHA, _IN]).saved == ()

    def test_greater_than_on_the_first_task_leaves_the_tasks(self) -> None:
        assert _scenario([*_TO_ALPHA, _IN]).tasks == _FIRST_FRAME

    def test_greater_than_on_a_task_with_a_subtask_saves_nothing(self) -> None:
        assert _scenario([*_TREE_TO_BRAVO_ONE[:-1], _IN], _TREE).saved == ()

    def test_greater_than_on_a_subtask_saves_nothing(self) -> None:
        assert _scenario([*_TREE_TO_BRAVO_ONE, _IN], _TREE).saved == ()

    def test_less_than_on_a_top_level_task_saves_nothing(self) -> None:
        assert _scenario([*_TO_BRAVO, _OUT]).saved == ()

    def test_less_than_on_a_top_level_task_leaves_the_tasks(self) -> None:
        tasks = _scenario([*_TO_BRAVO, _OUT]).tasks
        assert tasks == "  [ ] Alpha\n> [ ] Bravo\n  [ ] Charlie"

    def test_greater_than_with_the_focus_on_the_task_lists_saves_nothing(self) -> None:
        assert _scenario([_IN]).saved == ()

    def test_greater_than_with_the_focus_on_the_detail_saves_nothing(self) -> None:
        assert _scenario([*_TO_BRAVO, "l", _IN]).saved == ()

    def test_less_than_with_the_focus_on_the_detail_saves_nothing(self) -> None:
        assert _scenario([*_TREE_TO_BRAVO_ONE, "l", _OUT], _TREE).saved == ()


class TestTheChangeHolds:
    @_NOT_NESTED
    def test_a_new_run_shows_the_subtask(self) -> None:
        kept = _kept(_scenario([*_TO_BRAVO, _IN]))
        assert _scenario([*_TO_BRAVO], kept).tasks == "  [ ] Alpha\n>   [ ] Bravo\n  [ ] Charlie"

    @_NOT_NESTED
    def test_a_new_run_shows_the_top_level_task(self) -> None:
        kept = _kept(_scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE))
        tasks = _scenario([*_TREE_TO_BRAVO_ONE], kept).tasks
        assert tasks == "  [ ] Alpha\n  [ ] Bravo\n> [ ] Bravo one\n  [ ] Charlie"

    @_NOT_NESTED
    def test_the_store_text_reads_back_as_it_was_saved(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN]))
        assert store_from_text(store_to_text(saved)) == saved


class TestUTakesTheChangeBack:
    @_NOT_NESTED
    def test_u_after_greater_than_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_TO_BRAVO, _IN, *_U])) == _STORE

    @_NOT_NESTED
    def test_u_after_less_than_saves_the_store_as_it_was(self) -> None:
        assert _last_saved(_scenario([*_TREE_TO_BRAVO_ONE, _OUT, *_U], _TREE)) == _TREE

    @_NOT_NESTED
    def test_the_change_and_its_undo_are_two_saves(self) -> None:
        assert len(_scenario([*_TO_BRAVO, _IN, *_U]).saved) == 2


class TestTheGuardOfThePull:
    @_NOT_NESTED
    def test_greater_than_counts_one_change(self) -> None:
        assert local_change_count(_last_saved(_scenario([*_TO_BRAVO, _IN]))) == 1

    @_NOT_NESTED
    def test_less_than_counts_one_change(self) -> None:
        saved = _last_saved(_scenario([*_TREE_TO_BRAVO_ONE, _OUT], _TREE))
        assert local_change_count(saved) == 1

    @_NOT_NESTED
    def test_the_pull_is_refused_while_the_change_stands(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN]))
        assert (pull_refusal(saved, force=False) or "").startswith(
            "Nothing pulled: 1 change made on this machine"
        )

    @_NOT_NESTED
    def test_the_pull_is_not_refused_after_the_undo(self) -> None:
        saved = _last_saved(_scenario([*_TO_BRAVO, _IN, *_U]))
        assert pull_refusal(saved, force=False) is None

    @_NOT_NESTED
    def test_the_count_after_less_than_and_its_undo_is_none(self) -> None:
        saved = _last_saved(_scenario([*_TREE_TO_BRAVO_ONE, _OUT, *_U], _TREE))
        assert local_change_count(saved) == 0


class TestWhileTheBottomRowIsOpenOrADIsPending:
    def test_greater_than_types_its_character_in_the_row(self) -> None:
        assert _scenario([*_TO_BRAVO, "o", _IN]).title == ">"

    def test_less_than_types_its_character_in_the_row(self) -> None:
        assert _scenario([*_TREE_TO_BRAVO_ONE, "i", _OUT], _TREE).title == "Bravo one<"

    def test_greater_than_with_the_row_open_saves_nothing(self) -> None:
        assert _scenario([*_TO_BRAVO, "o", _IN]).saved == ()

    def test_a_pending_d_is_ended_by_greater_than_which_changes_nothing(self) -> None:
        assert _scenario([*_TO_BRAVO, "d", _IN]).saved == ()

    @_NOT_NESTED
    def test_the_key_after_it_acts_as_always(self) -> None:
        saved = _scenario([*_TO_BRAVO, "d", _IN, _IN]).saved
        assert len(saved) == 1
