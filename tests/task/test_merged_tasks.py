"""The merge of the tasks of a task list by a pull: the changes made here kept, those of Google
taken, and a task changed on both sides a conflict."""

from dataclasses import replace

import pytest

from punchlist.task import (
    Conflict,
    Link,
    MergedTasks,
    Task,
    TaskConflict,
    TaskStatus,
    based_tasks,
    merged_tasks,
    task_changes,
)

pytestmark = pytest.mark.model


def _task(key: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is its id."""
    return Task(key, key, "", TaskStatus.NEEDS_ACTION, None, None, "u", parent, position, False, ())


_PULLED = (_task("a", "10"), _task("b", "20"), _task("c", "30"), _task("c1", "10", "c"))
_BASE = based_tasks(_PULLED)


def _with(tasks: tuple[Task, ...], key: str, **fields: object) -> tuple[Task, ...]:
    """The tasks with the task of that id given those fields."""
    return tuple(replace(task, **fields) if task.id == key else task for task in tasks)


def _without(tasks: tuple[Task, ...], *keys: str) -> tuple[Task, ...]:
    """The tasks without the tasks of those ids."""
    return tuple(task for task in tasks if task.id not in keys)


def _merged(here: tuple[Task, ...], there: tuple[Task, ...]) -> MergedTasks:
    """The merge of the tasks held here and listed at Google against the base of the pull."""
    return merged_tasks(here, _BASE, there)


def _ids(merged: MergedTasks) -> list[str]:
    """The ids of the tasks the merge leaves, in their order."""
    return [task.id for task in merged.tasks]


class TestATaskChangedAtGoogleAlone:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        return _merged(_PULLED, _with(_PULLED, "b", title="Bravo at Google"))

    def test_it_is_google_s(self, merged: MergedTasks) -> None:
        assert merged.tasks[1].title == "Bravo at Google"

    def test_its_entry_is_google_s_so_it_is_no_change(self, merged: MergedTasks) -> None:
        assert task_changes(merged.tasks, merged.base) == ()

    def test_there_is_no_conflict(self, merged: MergedTasks) -> None:
        assert merged.conflicts == ()


class TestATaskTakenFromGoogle:
    def test_it_holds_the_hidden_flag_the_times_and_the_links_of_google(self) -> None:
        link = Link("email", "a mail", "https://example.invalid/m")
        there = _with(_PULLED, "b", hidden=True, completed="t", updated="v", links=(link,))
        assert _merged(_PULLED, there).tasks[1] == there[1]


class TestATaskDeletedAtGoogleAlone:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        return _merged(_PULLED, _without(_PULLED, "b"))

    def test_it_is_gone(self, merged: MergedTasks) -> None:
        assert _ids(merged) == ["a", "c", "c1"]

    def test_its_entry_is_gone_too(self, merged: MergedTasks) -> None:
        assert [entry.id for entry in merged.base] == ["a", "c", "c1"]


class TestATaskAddedAtGoogle:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        here = _with(_PULLED, "a", title="Alpha here")
        return _merged(here, (*_PULLED, _task("g", "40")))

    def test_it_comes_after_the_tasks_held(self, merged: MergedTasks) -> None:
        assert _ids(merged) == ["a", "b", "c", "c1", "g"]

    def test_its_entry_ends_the_base(self, merged: MergedTasks) -> None:
        assert merged.base[-1] == based_tasks((_task("g", "40"),))[0]

    def test_the_task_changed_here_is_still_the_one_change(self, merged: MergedTasks) -> None:
        assert [change.title for change in task_changes(merged.tasks, merged.base)] == [
            "Alpha here"
        ]


class TestTasksAddedAtGoogle:
    def test_they_come_in_the_order_google_lists_them(self) -> None:
        there = (*_PULLED, _task("h", "50"), _task("g", "40"))
        assert _ids(_merged(_PULLED, there))[-2:] == ["h", "g"]


class TestATaskChangedHereAlone:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        here = _with(_PULLED, "a", status=TaskStatus.COMPLETED, title="Alpha here")
        return _merged(here, _with(_PULLED, "b", title="Bravo at Google"))

    def test_it_is_kept_as_it_is_here(self, merged: MergedTasks) -> None:
        assert (merged.tasks[0].title, merged.tasks[0].status) == (
            "Alpha here",
            TaskStatus.COMPLETED,
        )

    def test_its_entry_is_kept_so_it_is_still_a_change(self, merged: MergedTasks) -> None:
        assert merged.base[0] == _BASE[0]

    def test_there_is_no_conflict(self, merged: MergedTasks) -> None:
        assert merged.conflicts == ()


class TestATaskAddedHere:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        return _merged((*_PULLED, _task("local-g", "15")), _PULLED)

    def test_it_is_kept(self, merged: MergedTasks) -> None:
        assert _ids(merged) == ["a", "b", "c", "c1", "local-g"]

    def test_it_has_no_entry_so_it_is_still_added(self, merged: MergedTasks) -> None:
        assert "local-g" not in [entry.id for entry in merged.base]


class TestATaskDeletedHere:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        return _merged(_without(_PULLED, "b"), _with(_PULLED, "a", title="Alpha at Google"))

    def test_it_stays_deleted(self, merged: MergedTasks) -> None:
        assert _ids(merged) == ["a", "c", "c1"]

    def test_its_entry_is_kept_so_it_is_still_a_change(self, merged: MergedTasks) -> None:
        assert [entry.id for entry in merged.base] == ["a", "b", "c", "c1"]


class TestATaskDeletedOnBothSides:
    @pytest.fixture
    def merged(self) -> MergedTasks:
        return _merged(_without(_PULLED, "b"), _without(_PULLED, "b"))

    def test_it_is_no_conflict(self, merged: MergedTasks) -> None:
        assert merged.conflicts == ()

    def test_its_entry_is_gone_so_it_is_no_change(self, merged: MergedTasks) -> None:
        assert task_changes(merged.tasks, merged.base) == ()


class TestATaskChangedTheSameOnBothSides:
    """A change Google took and the store did not, as a push can leave it (S-0050#1)."""

    @pytest.fixture
    def merged(self) -> MergedTasks:
        here = _with(_PULLED, "a", title="Alpha same", status=TaskStatus.COMPLETED)
        there = _with(here, "a", completed="set at Google")
        return _merged(here, there)

    def test_it_is_no_conflict(self, merged: MergedTasks) -> None:
        assert merged.conflicts == ()

    def test_it_is_google_s(self, merged: MergedTasks) -> None:
        assert merged.tasks[0].completed == "set at Google"

    def test_it_is_no_change_left(self, merged: MergedTasks) -> None:
        assert task_changes(merged.tasks, merged.base) == ()


class TestATaskMovedHereAndAtGoogleToAnotherPlace:
    def test_it_is_a_conflict(self) -> None:
        here = _with(_PULLED, "a", position="25")
        there = _with(_PULLED, "a", position="35")
        assert _merged(here, there).conflicts == (
            TaskConflict(Conflict.CHANGED_ON_BOTH_SIDES, "a", "a"),
        )


class TestATaskChangedOnBothSidesInDifferentFields:
    def test_it_is_a_conflict_named_by_its_title_here(self) -> None:
        here = _with(_PULLED, "b", title="Bravo here")
        there = _with(_PULLED, "b", notes="notes at Google")
        assert _merged(here, there).conflicts == (
            TaskConflict(Conflict.CHANGED_ON_BOTH_SIDES, "Bravo here", "b"),
        )


class TestATaskChangedHereAndDeletedAtGoogle:
    def test_it_is_a_conflict(self) -> None:
        here = _with(_PULLED, "b", title="Bravo here")
        assert _merged(here, _without(_PULLED, "b")).conflicts == (
            TaskConflict(Conflict.DELETED_AT_GOOGLE, "Bravo here", "b"),
        )


class TestATaskDeletedHereAndChangedAtGoogle:
    def test_it_is_a_conflict_named_by_the_title_of_its_entry(self) -> None:
        there = _with(_PULLED, "b", title="Bravo at Google")
        assert _merged(_without(_PULLED, "b"), there).conflicts == (
            TaskConflict(Conflict.DELETED_HERE, "b", "b"),
        )


class TestATaskAddedHereUnderAParentDeletedAtGoogle:
    def test_it_is_a_conflict(self) -> None:
        here = (*_PULLED, _task("local-g", "20", "a"))
        assert _merged(here, _without(_PULLED, "a")).conflicts == (
            TaskConflict(Conflict.PARENT_DELETED, "local-g", "local-g"),
        )


class TestATaskMadeASubtaskHereOfATaskDeletedAtGoogle:
    def test_it_is_a_conflict(self) -> None:
        here = _with(_PULLED, "b", parent="a", position="10")
        assert _merged(here, _without(_PULLED, "a")).conflicts == (
            TaskConflict(Conflict.PARENT_DELETED, "b", "b"),
        )


class TestATaskAddedAtGoogleUnderAParentDeletedHere:
    def test_it_is_a_conflict_named_by_its_title_at_google(self) -> None:
        there = (*_PULLED, _task("g", "20", "a"))
        assert _merged(_without(_PULLED, "a"), there).conflicts == (
            TaskConflict(Conflict.PARENT_DELETED, "g", "g"),
        )


class TestATaskChangedHereUnderAParentTheBaseDoesNotHold:
    """A subtask Google lists under a parent it does not list: no task was deleted."""

    _THERE = (_task("a", "10"), _task("o", "20", "p"))
    _ORPHANS = based_tasks(_THERE)
    _HERE = _with(_THERE, "o", title="o here")

    def test_it_is_no_conflict(self) -> None:
        assert merged_tasks(self._HERE, self._ORPHANS, self._THERE).conflicts == ()

    def test_it_is_kept_under_that_parent(self) -> None:
        merged = merged_tasks(self._HERE, self._ORPHANS, self._THERE)
        assert merged.tasks == self._HERE

    def test_a_task_added_beside_it_is_no_conflict(self) -> None:
        here = (*self._THERE, _task("local-g", "30", "p"))
        assert merged_tasks(here, self._ORPHANS, self._THERE).conflicts == ()


class TestATaskChangedHereUnderAParentDeletedOnBothSides:
    def test_it_is_a_conflict(self) -> None:
        here = (*_PULLED[:2], replace(_PULLED[3], title="c1 here"))
        there = _without(_PULLED, "c")
        assert _merged(here, there).conflicts == (
            TaskConflict(Conflict.PARENT_DELETED, "c1 here", "c1"),
        )


class TestASubtaskAddedHereUnderATaskChangedOnBothSides:
    def test_the_task_is_the_one_conflict(self) -> None:
        here = (*_with(_PULLED, "a", title="Alpha here"), _task("local-g", "10", "a"))
        there = _with(_PULLED, "a", title="Alpha at Google")
        assert _merged(here, there).conflicts == (
            TaskConflict(Conflict.CHANGED_ON_BOTH_SIDES, "Alpha here", "a"),
        )


class TestATaskDeletedAtGoogleWithItsSubtasks:
    def test_it_is_no_conflict_where_neither_was_changed_here(self) -> None:
        assert _merged(_PULLED, _without(_PULLED, "c", "c1")).conflicts == ()


class TestASubtaskGoogleListsUnderAParentGoogleDeleted:
    def test_it_is_no_conflict_where_neither_was_changed_here(self) -> None:
        assert _merged(_PULLED, _without(_PULLED, "c")).conflicts == ()


class TestTheChangesMadeHereAfterTheMerge:
    def test_they_are_those_held_before_in_the_same_order(self) -> None:
        here = (
            *_without(_with(_PULLED, "a", title="Alpha here"), "b"),
            _task("local-g", "15"),
        )
        there = (*_with(_PULLED, "c", title="Charlie at Google"), _task("g", "40"))
        merged = _merged(here, there)
        assert task_changes(merged.tasks, merged.base) == task_changes(here, _BASE)


class TestNoChangeOnEitherSide:
    def test_the_tasks_are_those_of_google(self) -> None:
        assert _merged(_PULLED, _PULLED) == MergedTasks(_PULLED, _BASE)
