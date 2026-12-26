"""The base of a task holds its title: its keys, how an entry with no title is read, the count."""

from dataclasses import replace

import pytest

from punchlist.task import (
    BaseTask,
    Task,
    TaskError,
    TaskStatus,
    base_task_from_json,
    base_task_to_json,
    based_tasks,
    changed_task_count,
)

pytestmark = pytest.mark.model


def _task(id: str, title: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())


_TASKS = (_task("a", "Alpha"), _task("b", "Bravo"))
_KEYS = {"id": "a", "status": "needsAction", "parent": None, "position": "10"}


def _retitled(tasks: tuple[Task, ...], index: int, title: str) -> tuple[Task, ...]:
    """The tasks with the title of the one at `index` replaced."""
    return tuple(replace(task, title=title) if i == index else task for i, task in enumerate(tasks))


class TestTheTitleOfAnEntry:
    def test_an_entry_holds_the_title_of_its_task(self) -> None:
        assert based_tasks(_TASKS)[0].title == "Alpha"

    def test_an_entry_writes_its_title(self) -> None:
        assert base_task_to_json(based_tasks(_TASKS)[0])["title"] == "Alpha"

    def test_an_entry_is_read_back(self) -> None:
        entry = based_tasks(_TASKS)[0]
        assert base_task_from_json(base_task_to_json(entry), {}) == entry

    def test_the_title_of_the_keys_is_the_title_read(self) -> None:
        held = {"a": _task("a", "Now")}
        assert base_task_from_json({**_KEYS, "title": "Old"}, held).title == "Old"

    def test_an_empty_title_is_read_as_it_is(self) -> None:
        assert base_task_from_json({**_KEYS, "title": ""}, {"a": _task("a", "Now")}).title == ""


class TestAnEntryWithNoTitle:
    def test_it_takes_the_title_the_task_of_its_id_holds(self) -> None:
        assert base_task_from_json(_KEYS, {"a": _task("a", "Now")}) == BaseTask(
            "a", TaskStatus.NEEDS_ACTION, None, "10", "Now", "", None
        )

    def test_it_is_empty_where_no_task_has_its_id(self) -> None:
        assert base_task_from_json(_KEYS, {"b": _task("b", "Bravo")}).title == ""

    @pytest.mark.parametrize("title", [None, 3, ["a"]])
    def test_a_title_that_is_no_text_is_refused(self, title: object) -> None:
        with pytest.raises(TaskError):
            base_task_from_json({**_KEYS, "title": title}, {})


class TestTheCountOfTheTitlesChanged:
    def test_a_title_changed_counts_one(self) -> None:
        assert changed_task_count(_retitled(_TASKS, 0, "Zed"), based_tasks(_TASKS)) == 1

    def test_two_titles_changed_count_two(self) -> None:
        tasks = _retitled(_retitled(_TASKS, 0, "Zed"), 1, "Yak")
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 2

    def test_a_title_changed_and_changed_back_counts_none(self) -> None:
        tasks = _retitled(_retitled(_TASKS, 0, "Zed"), 0, "Alpha")
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 0

    def test_a_task_added_counts_one_whatever_its_title(self) -> None:
        tasks = (*_TASKS, _task("n", "New"))
        assert changed_task_count(_retitled(tasks, 2, "Newer"), based_tasks(_TASKS)) == 1

    def test_a_title_changed_with_no_base_counts_none(self) -> None:
        assert changed_task_count(_retitled(_TASKS, 0, "Zed"), None) == 0

    def test_a_task_marked_done_and_retitled_counts_one(self) -> None:
        done = replace(_TASKS[0], title="Zed", status=TaskStatus.COMPLETED)
        assert changed_task_count((done, _TASKS[1]), based_tasks(_TASKS)) == 1
