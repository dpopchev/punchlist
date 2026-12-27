"""The moves of the view: j and k inside the focused column, the columns to its right following."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, moved_down_view, moved_up_view

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, notes: str = "", parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, notes, status, None, None, "", parent, position, False, ())


# Three task lists: two tasks (the second a subtask of the first), one task, and none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (_task("a", "1", notes="n1\nn2\nn3"), _task("s", "1", parent="a"), _task("b", "2")),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)


def test_j_on_the_task_lists_selects_the_next_task_list() -> None:
    assert moved_down_view(View(), _STORE) == View(Column.LISTS, 1, 0, DetailField.TITLE)


def test_j_on_the_last_task_list_stays_on_it() -> None:
    assert moved_down_view(View(list_selected=2), _STORE) == View(list_selected=2)


def test_k_on_the_task_lists_selects_the_previous_task_list() -> None:
    assert moved_up_view(View(list_selected=1), _STORE) == View()


def test_k_on_the_first_task_list_stays_on_it() -> None:
    assert moved_up_view(View(), _STORE) == View()


def test_another_task_list_selects_its_first_task() -> None:
    assert moved_down_view(View(task_selected=2), _STORE).task_selected == 0


def test_another_task_list_shows_its_detail_with_the_title_selected() -> None:
    view = View(field_selected=DetailField.DUE)
    assert moved_down_view(view, _STORE).field_selected is DetailField.TITLE


def test_j_kept_on_the_last_task_list_keeps_its_selected_task() -> None:
    view = View(list_selected=2, task_selected=2)
    assert moved_down_view(view, _STORE).task_selected == 2


def test_j_on_the_tasks_selects_the_next_task() -> None:
    assert moved_down_view(View(Column.TASKS), _STORE) == View(
        Column.TASKS, 0, 1, DetailField.TITLE
    )


def test_j_on_the_last_task_stays_on_it() -> None:
    view = View(Column.TASKS, 0, 2, DetailField.TITLE)
    assert moved_down_view(view, _STORE) == view


def test_k_on_the_tasks_selects_the_previous_task() -> None:
    assert moved_up_view(View(Column.TASKS, 0, 1, DetailField.TITLE), _STORE) == View(Column.TASKS)


def test_another_task_shows_its_detail_with_the_title_selected() -> None:
    view = View(Column.TASKS, 0, 0, DetailField.DUE)
    assert moved_down_view(view, _STORE).field_selected is DetailField.TITLE


def test_the_task_lists_stay_selected_while_the_tasks_move() -> None:
    assert moved_down_view(View(Column.TASKS, 1, 0, DetailField.TITLE), _STORE).list_selected == 1


def test_j_on_a_task_list_with_no_task_keeps_the_focus_and_the_selection() -> None:
    view = View(Column.TASKS, 2, 0, DetailField.TITLE)
    assert moved_down_view(view, _STORE) == view
