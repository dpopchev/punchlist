"""What the view asks and answers about o, O and dd with the focus on the task lists."""

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Column,
    View,
    deletes_list,
    list_deletion_question,
    opens_list_title_row,
)

pytestmark = pytest.mark.view


def _task(id: str, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", hidden, ())


# One holds a, b and a hidden h; Two none; Three one task; Four a hidden task alone.
_STORE = Store(
    (
        StoredList(TaskList("l1", "One", ""), (_task("a"), _task("b"), _task("h", hidden=True))),
        StoredList(TaskList("l2", "Two", ""), ()),
        StoredList(TaskList("l3", "Three", ""), (_task("c"),)),
        StoredList(TaskList("l4", "Four", ""), (_task("d", hidden=True),)),
    )
)


class TestTheRowOfAnAddedTaskListOpens:
    def test_with_the_focus_on_the_task_lists(self) -> None:
        assert opens_list_title_row(View(Column.LISTS), _STORE)

    def test_with_the_focus_on_the_task_lists_of_a_store_with_none(self) -> None:
        assert opens_list_title_row(View(Column.LISTS), Store())

    def test_not_with_the_focus_on_the_tasks(self) -> None:
        assert not opens_list_title_row(View(Column.TASKS), _STORE)

    def test_not_with_the_focus_on_the_detail(self) -> None:
        assert not opens_list_title_row(View(Column.DETAIL), _STORE)


class TestDDDeletesATaskList:
    def test_with_the_focus_on_the_task_lists(self) -> None:
        assert deletes_list(View(Column.LISTS), _STORE)

    def test_not_in_a_store_with_none(self) -> None:
        assert not deletes_list(View(Column.LISTS), Store())

    def test_not_on_a_row_that_is_not_there(self) -> None:
        assert not deletes_list(View(Column.LISTS, 4), _STORE)

    def test_not_with_the_focus_on_the_tasks(self) -> None:
        assert not deletes_list(View(Column.TASKS), _STORE)

    def test_not_with_the_focus_on_the_detail(self) -> None:
        assert not deletes_list(View(Column.DETAIL), _STORE)


class TestTheQuestion:
    def test_a_task_list_with_tasks_is_asked_for_with_their_number_hidden_ones_included(
        self,
    ) -> None:
        assert list_deletion_question(View(Column.LISTS), _STORE) == (
            "Delete this task list with its 3 tasks? y deletes, any other key keeps"
        )

    def test_one_task_is_in_the_singular(self) -> None:
        assert list_deletion_question(View(Column.LISTS, 2), _STORE) == (
            "Delete this task list with its 1 task? y deletes, any other key keeps"
        )

    def test_a_task_list_with_hidden_tasks_alone_is_asked_for(self) -> None:
        assert list_deletion_question(View(Column.LISTS, 3), _STORE) is not None

    def test_a_task_list_with_no_task_is_not_asked_for(self) -> None:
        assert list_deletion_question(View(Column.LISTS, 1), _STORE) is None

    def test_nothing_is_asked_with_the_focus_on_the_tasks(self) -> None:
        assert list_deletion_question(View(Column.TASKS), _STORE) is None

    def test_nothing_is_asked_in_a_store_with_none(self) -> None:
        assert list_deletion_question(View(Column.LISTS), Store()) is None
