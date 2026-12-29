"""x of the view with the setting after_done: the selection stays on the row or follows the task."""

import pytest

from punchlist.after_done import AfterDone
from punchlist.detail import DetailField
from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    recorded_change,
    toggle_selected_task,
    undone_change,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


# The rows of the one task list are a, d, c (completed): a hidden b stands between a and c.
_STORE = Store(
    (
        StoredList(
            TaskList("l", "One", ""),
            (
                _task("a", "1"),
                _task("b", "2", hidden=True),
                _task("c", "3", done=True),
                _task("d", "4"),
            ),
        ),
    )
)
_ON_A = View(Column.TASKS, 0, 0, DetailField.DUE)
_ON_C = View(Column.TASKS, 0, 2)


def _marked(view: View, after_done: AfterDone) -> Arrangement:
    """The arrangement after x on the view, the save kept for nothing."""
    return toggle_selected_task(view, _STORE, lambda store: None, after_done)


def _rows(arranged: Arrangement) -> list[str]:
    """The ids of the tasks in the rows after the change."""
    return [task.id for task in outline_tasks(arranged.store.lists[0].tasks)]


def _selected_id(arranged: Arrangement) -> str:
    """The id of the task the selected row stands for."""
    return outline_tasks(arranged.store.lists[0].tasks)[arranged.view.task_selected].id


class TestXOnAnOpenTask:
    def test_the_task_goes_below_the_open_ones(self) -> None:
        assert _rows(_marked(_ON_A, AfterDone.STAY)) == ["d", "a", "c"]

    def test_with_stay_the_selected_row_is_the_row_it_was(self) -> None:
        assert _marked(_ON_A, AfterDone.STAY).view.task_selected == 0

    def test_with_stay_the_task_that_took_the_row_is_selected(self) -> None:
        assert _selected_id(_marked(_ON_A, AfterDone.STAY)) == "d"

    def test_with_stay_the_title_of_the_detail_is_selected_for_the_task_that_took_the_row(
        self,
    ) -> None:
        assert _marked(_ON_A, AfterDone.STAY).view.field_selected is DetailField.TITLE

    def test_with_follow_the_selection_goes_with_the_task(self) -> None:
        assert _selected_id(_marked(_ON_A, AfterDone.FOLLOW)) == "a"

    def test_with_follow_the_row_is_the_one_below_the_open_ones(self) -> None:
        assert _marked(_ON_A, AfterDone.FOLLOW).view.task_selected == 1

    def test_with_follow_the_field_of_the_detail_stays(self) -> None:
        assert _marked(_ON_A, AfterDone.FOLLOW).view.field_selected is DetailField.DUE


class TestXOnACompletedTask:
    def test_the_task_returns_among_the_open_ones_at_the_place_its_position_gives(self) -> None:
        assert _rows(_marked(_ON_C, AfterDone.STAY)) == ["a", "c", "d"]

    def test_with_stay_the_selected_row_is_the_row_it_was(self) -> None:
        assert _marked(_ON_C, AfterDone.STAY).view.task_selected == 2

    def test_with_stay_the_task_that_took_the_row_is_selected(self) -> None:
        assert _selected_id(_marked(_ON_C, AfterDone.STAY)) == "d"

    def test_with_follow_the_selection_goes_with_the_task(self) -> None:
        assert _selected_id(_marked(_ON_C, AfterDone.FOLLOW)) == "c"


class TestNothingButTheStatusIsSaved:
    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_every_position_and_parent_are_as_they_were(self, after_done: AfterDone) -> None:
        tasks = _marked(_ON_A, after_done).store.lists[0].tasks
        assert [(task.parent, task.position) for task in tasks] == [
            (task.parent, task.position) for task in _STORE.lists[0].tasks
        ]

    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_the_save_is_given_the_store_once(self, after_done: AfterDone) -> None:
        saved: list[Store] = []
        toggle_selected_task(_ON_A, _STORE, saved.append, after_done)
        assert len(saved) == 1


class TestXWhereItChangesNothing:
    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_on_the_task_lists_the_arrangement_is_as_it_was(self, after_done: AfterDone) -> None:
        view = View(Column.LISTS, 0, 0)
        assert _marked(view, after_done) == Arrangement(view, _STORE)

    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_on_a_row_that_is_not_there_the_arrangement_is_as_it_was(
        self, after_done: AfterDone
    ) -> None:
        view = View(Column.TASKS, 0, 9)
        assert _marked(view, after_done) == Arrangement(view, _STORE)


class TestUTakesXBack:
    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_the_view_comes_back_as_it_was_with_its_selection(self, after_done: AfterDone) -> None:
        marked = _marked(_ON_A, after_done)
        past = recorded_change((), Arrangement(_ON_A, _STORE), marked)
        assert undone_change(marked.view, marked.store, lambda store: None, past).view == _ON_A

    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_the_store_comes_back_as_it_was(self, after_done: AfterDone) -> None:
        marked = _marked(_ON_A, after_done)
        past = recorded_change((), Arrangement(_ON_A, _STORE), marked)
        assert undone_change(marked.view, marked.store, lambda store: None, past).store == _STORE
