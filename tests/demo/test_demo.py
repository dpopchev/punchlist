"""The demo store: a pure value, the tour of the view that the first run of punch writes."""

import re

import pytest

from punchlist.demo import demo_store
from punchlist.store import Store, StoredList, store_from_text, store_to_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_LIST_TITLE_WIDTH = 10  # 12 wide inside at 80 columns, 16 at 110; the mark takes two
_TASK_TITLE_WIDTH = 20  # 28 wide inside at 80 columns, 40 at 110; mark, box and depth take 8
_KEYS = ("j", "k", "h", "l", "Enter", "q", "J", "K", "x", "i", "dd", "u")
# A key names a key when it stands alone: no letter, digit or underscore on either side of it.
_KEY_WORD = re.compile(r"(?<!\w)(" + "|".join(_KEYS) + r")(?!\w)")
_GOOGLE_ID = re.compile(r"[A-Za-z0-9_-]+")


def _tasks(store: Store) -> list[Task]:
    """Every task of the store, in order."""
    return [task for stored in store.lists for task in stored.tasks]


def _list(title: str) -> StoredList:
    """The task list of that title in the demo; an empty one with no title when there is none."""
    nothing = StoredList(TaskList("", "", ""), ())
    return next((s for s in demo_store().lists if s.task_list.title == title), nothing)


class TestTheTaskLists:
    def test_there_are_four_in_the_order_of_the_tour(self) -> None:
        assert [s.task_list.title for s in demo_store().lists] == [
            "Start here",
            "Arrange",
            "Full task",
            "Empty",
        ]

    def test_no_title_is_wider_than_the_column_of_the_task_lists(self) -> None:
        widths = (len(s.task_list.title) for s in demo_store().lists)
        assert max(widths, default=99) <= _LIST_TITLE_WIDTH

    def test_one_holds_no_task(self) -> None:
        assert [s.tasks for s in demo_store().lists if s.task_list.title == "Empty"] == [()]


class TestTheSteps:
    def test_no_title_is_wider_than_the_column_of_the_tasks(self) -> None:
        widths = (len(task.title) for task in _tasks(demo_store()))
        assert max(widths, default=99) <= _TASK_TITLE_WIDTH

    @pytest.mark.parametrize("task", _tasks(demo_store()), ids=lambda task: task.id)
    def test_every_task_names_a_key_of_the_view(self, task: Task) -> None:
        assert any(_KEY_WORD.search(text) for text in (task.title, task.notes))

    @pytest.mark.parametrize("key", _KEYS)
    def test_each_key_of_the_view_is_named_by_a_step(self, key: str) -> None:
        assert any(t.title.startswith(f"Press {key}:") for t in _tasks(demo_store()))

    def test_a_step_that_says_press_names_a_key_of_the_view(self) -> None:
        titles = [t.title for t in _tasks(demo_store())]
        pressed = {m.group(1) for title in titles if (m := re.match(r"Press (\w+):", title))}
        assert pressed == set(_KEYS)

    def test_the_last_step_of_the_first_task_list_names_the_login(self) -> None:
        assert "punch login" in " ".join(t.notes for t in _list("Start here").tasks[-1:])

    def test_the_last_step_of_the_first_task_list_names_the_pull(self) -> None:
        assert "punch pull" in " ".join(t.notes for t in _list("Start here").tasks[-1:])

    def test_a_task_has_notes_a_due_date_and_a_subtask(self) -> None:
        tasks = _list("Full task").tasks
        parents = {task.parent for task in tasks}
        full = [t for t in tasks if t.notes and t.due and t.id in parents]
        assert [t.title for t in full] == ["A task with it all"]

    def test_the_due_date_is_the_day_the_detail_shows(self) -> None:
        assert [t.due for t in _list("Full task").tasks[:1]] == ["2030-01-01T00:00:00.000Z"]

    def test_a_task_is_completed_with_its_time(self) -> None:
        done = [t for t in _tasks(demo_store()) if t.status is TaskStatus.COMPLETED and t.completed]
        assert [t.title for t in done] == ["A done task"]

    def test_no_other_task_is_completed(self) -> None:
        open_tasks = [t for t in _tasks(demo_store()) if t.status is TaskStatus.NEEDS_ACTION]
        assert len(open_tasks) == len(_tasks(demo_store())) - 1


class TestTheIds:
    """Guards in the first form of the function, which holds no task list at all."""

    def test_every_id_is_one_google_never_gives(self) -> None:
        store = demo_store()
        ids = [s.task_list.id for s in store.lists] + [t.id for t in _tasks(store)]
        assert [i for i in ids if _GOOGLE_ID.fullmatch(i)] == []

    def test_no_id_is_given_twice(self) -> None:
        store = demo_store()
        ids = [s.task_list.id for s in store.lists] + [t.id for t in _tasks(store)]
        assert len(set(ids)) == len(ids)

    def test_a_subtask_has_its_parent_in_its_own_task_list(self) -> None:
        stored = _list("Full task")
        ids = {t.id for t in stored.tasks}
        assert {t.parent for t in stored.tasks if t.parent} <= ids

    def test_the_text_of_the_store_is_plain_ascii(self) -> None:
        assert store_to_text(demo_store()).isascii()

    def test_the_store_is_the_same_after_its_text_is_read_again(self) -> None:
        assert store_from_text(store_to_text(demo_store())) == demo_store()

    def test_the_demo_is_one_value_every_time(self) -> None:
        assert demo_store() == demo_store()
