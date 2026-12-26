"""The base of a task holds its notes and its due date: the keys, an older entry, the count."""

from dataclasses import replace

import pytest

from punchlist.task import (
    Task,
    TaskError,
    TaskStatus,
    base_task_from_json,
    base_task_to_json,
    based_tasks,
    changed_task_count,
)

pytestmark = pytest.mark.model

_DUE = "2027-01-15T00:00:00.000Z"


def _task(id: str, notes: str, due: str | None) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, "10", False, ())


_TASKS = (_task("a", "First\nSecond", _DUE), _task("b", "", None))
_HELD = {task.id: task for task in _TASKS}
_KEYS = {"id": "a", "status": "needsAction", "parent": None, "position": "10", "title": "a"}


def _changed(index: int, **changes: str | None) -> tuple[Task, ...]:
    """The tasks with the one at `index` given the changes."""
    return tuple(replace(task, **changes) if i == index else task for i, task in enumerate(_TASKS))


class TestTheNotesAndTheDueDateOfAnEntry:
    def test_an_entry_holds_the_notes_of_its_task(self) -> None:
        assert based_tasks(_TASKS)[0].notes == "First\nSecond"

    def test_an_entry_holds_the_due_date_of_its_task(self) -> None:
        assert based_tasks(_TASKS)[0].due == _DUE

    def test_an_entry_of_a_task_with_none_holds_no_due_date(self) -> None:
        assert based_tasks(_TASKS)[1].due is None

    def test_an_entry_writes_its_notes(self) -> None:
        assert base_task_to_json(based_tasks(_TASKS)[0]).get("notes") == "First\nSecond"

    def test_an_entry_writes_its_due_date(self) -> None:
        assert base_task_to_json(based_tasks(_TASKS)[0]).get("due") == _DUE

    def test_an_entry_writes_a_due_date_of_none(self) -> None:
        keys = base_task_to_json(based_tasks(_TASKS)[1])
        assert ("due", None) in keys.items()

    def test_an_entry_is_read_back_whole(self) -> None:
        entry = based_tasks(_TASKS)[0]
        assert base_task_from_json(base_task_to_json(entry), {}) == entry

    def test_the_notes_of_the_keys_are_the_notes_read(self) -> None:
        assert base_task_from_json({**_KEYS, "notes": "Old"}, _HELD).notes == "Old"

    def test_a_due_date_of_none_in_the_keys_is_read_as_none(self) -> None:
        assert base_task_from_json({**_KEYS, "due": None}, _HELD).due is None


class TestAnEntryWrittenBefore:
    def test_with_no_notes_key_it_takes_the_notes_of_the_task_of_its_id(self) -> None:
        assert base_task_from_json(_KEYS, _HELD).notes == "First\nSecond"

    def test_with_no_due_key_it_takes_the_due_date_of_the_task_of_its_id(self) -> None:
        assert base_task_from_json(_KEYS, _HELD).due == _DUE

    def test_with_no_task_of_its_id_the_notes_are_empty(self) -> None:
        assert base_task_from_json({**_KEYS, "id": "z"}, _HELD).notes == ""

    def test_with_no_task_of_its_id_there_is_no_due_date(self) -> None:
        assert base_task_from_json({**_KEYS, "id": "z"}, _HELD).due is None

    def test_it_counts_no_change(self) -> None:
        entry = base_task_from_json(_KEYS, _HELD)
        assert changed_task_count(_TASKS[:1], (entry,)) == 0


class TestARefusedEntry:
    @pytest.mark.parametrize("notes", [None, 3, ["a"]])
    def test_notes_that_are_no_text_are_refused(self, notes: object) -> None:
        with pytest.raises(TaskError):
            base_task_from_json({**_KEYS, "notes": notes}, _HELD)

    @pytest.mark.parametrize("due", [3, ["a"], {"day": 1}])
    def test_a_due_date_that_is_no_text_is_refused(self, due: object) -> None:
        with pytest.raises(TaskError):
            base_task_from_json({**_KEYS, "due": due}, _HELD)


class TestTheCountOfTheNotesAndTheDueDatesChanged:
    def test_notes_changed_count_one(self) -> None:
        assert changed_task_count(_changed(0, notes="Other"), based_tasks(_TASKS)) == 1

    def test_notes_given_to_a_task_with_none_count_one(self) -> None:
        assert changed_task_count(_changed(1, notes="New"), based_tasks(_TASKS)) == 1

    def test_notes_changed_back_count_none(self) -> None:
        tasks = _changed(0, notes="First\nSecond")
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 0

    def test_a_due_date_changed_counts_one(self) -> None:
        tasks = _changed(0, due="2027-02-01T00:00:00.000Z")
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 1

    def test_a_due_date_taken_away_counts_one(self) -> None:
        assert changed_task_count(_changed(0, due=None), based_tasks(_TASKS)) == 1

    def test_a_due_date_given_back_counts_none(self) -> None:
        assert changed_task_count(_changed(0, due=_DUE), based_tasks(_TASKS)) == 0

    def test_notes_and_a_due_date_of_one_task_count_one(self) -> None:
        tasks = tuple(replace(task, notes="x", due=None) for task in _TASKS[:1]) + _TASKS[1:]
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 1

    def test_notes_changed_with_no_base_count_none(self) -> None:
        assert changed_task_count(_changed(0, notes="Other"), None) == 0
