"""The adding of a task to a task list of a store: one task in one task list, nothing else."""

import pytest

from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList, store_from_text, store_to_text, with_added_task
from punchlist.task import BaseTask, Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# Drawn in the first task list: a, a1, b; h is hidden and no row. The second holds x and y, the
# third none. The first task list holds a base, as one a pull left.
_FIRST = (_task("b", "3"), _task("h", "2", hidden=True), _task("a1", "1", "a"), _task("a", "1"))
_STORE = Store(
    (
        StoredList(TaskList("l1", "One", ""), _FIRST, based_tasks(_FIRST), "One"),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
        StoredList(TaskList("l3", "Three", ""), ()),
    )
)


def _below(list_index: int, task_index: int, title: str = "New") -> Store:
    """The store with a task titled `title`, its id `n`, below the task in the row."""
    return with_added_task(_STORE, list_index, task_index, title=title, task_id="n", below=True)


def _above(list_index: int, task_index: int, title: str = "New") -> Store:
    """The store with a task titled `title`, its id `n`, above the task in the row."""
    return with_added_task(_STORE, list_index, task_index, title=title, task_id="n", below=False)


def _rows(store: Store, list_index: int) -> list[str]:
    """The ids of the rows of one task list, in the order the column draws them."""
    return [task.id for task in outline_tasks(store.lists[list_index].tasks)]


class TestATaskBelow:
    def test_a_top_level_task_gets_it_after_its_subtree(self) -> None:
        assert _rows(_below(0, 0), 0) == ["a", "a1", "n", "b"]

    def test_a_subtask_gets_a_sibling_subtask(self) -> None:
        assert _rows(_below(0, 1), 0) == ["a", "a1", "n", "b"]

    def test_a_subtask_gets_the_same_parent(self) -> None:
        assert _below(0, 1).lists[0].tasks[-1].parent == "a"

    def test_the_last_task_gets_it_last(self) -> None:
        assert _rows(_below(0, 2), 0) == ["a", "a1", "b", "n"]

    def test_a_task_of_the_second_task_list_gets_it_there(self) -> None:
        assert _rows(_below(1, 0), 1) == ["x", "n", "y"]


class TestATaskAbove:
    def test_the_first_task_gets_it_first(self) -> None:
        assert _rows(_above(0, 0), 0) == ["n", "a", "a1", "b"]

    def test_a_task_gets_it_before_itself(self) -> None:
        assert _rows(_above(0, 2), 0) == ["a", "a1", "n", "b"]


class TestATaskListWithNoTask:
    def test_it_gets_its_first_task_below(self) -> None:
        assert _rows(_below(2, 0), 2) == ["n"]

    def test_it_gets_its_first_task_above(self) -> None:
        assert _rows(_above(2, 0), 2) == ["n"]


class TestWhatStaysAsItWas:
    def test_the_other_task_lists_are_the_same(self) -> None:
        assert _below(0, 0).lists[1:] == _STORE.lists[1:]

    def test_the_task_lists_keep_their_order(self) -> None:
        assert [stored.task_list.id for stored in _below(1, 0).lists] == ["l1", "l2", "l3"]

    def test_every_task_of_the_task_list_stays_as_it_was(self) -> None:
        assert _below(0, 0).lists[0].tasks[:-1] == _FIRST

    def test_the_hidden_task_stays(self) -> None:
        assert _task("h", "2", hidden=True) in _below(0, 0).lists[0].tasks

    def test_the_new_task_is_the_last_of_the_tuple(self) -> None:
        assert _below(0, 0).lists[0].tasks[-1].id == "n"

    def test_the_new_task_has_the_title_given(self) -> None:
        assert _below(0, 0, "Buy milk").lists[0].tasks[-1].title == "Buy milk"

    def test_the_base_is_as_it_was(self) -> None:
        assert _below(0, 0).lists[0].base == based_tasks(_FIRST)

    def test_a_task_list_with_no_base_has_none_after(self) -> None:
        assert _below(1, 0).lists[1].base is None

    def test_the_base_holds_no_entry_of_the_new_task(self) -> None:
        base: tuple[BaseTask, ...] = _below(0, 0).lists[0].base or ()
        assert "n" not in [entry.id for entry in base]

    def test_it_holds_after_the_text_of_the_store(self) -> None:
        assert store_from_text(store_to_text(_below(0, 0))) == _below(0, 0)


class TestNothingIsAdded:
    def test_a_task_list_that_is_not_there_gives_the_store_itself(self) -> None:
        assert _below(3, 0) is _STORE

    def test_a_negative_task_list_gives_the_store_itself(self) -> None:
        assert _below(-1, 0) is _STORE

    def test_a_row_that_is_not_there_gives_the_store_itself(self) -> None:
        assert _below(0, 4) is _STORE

    def test_an_id_the_task_list_holds_gives_the_store_itself(self) -> None:
        assert with_added_task(_STORE, 0, 0, title="New", task_id="b", below=True) is _STORE
