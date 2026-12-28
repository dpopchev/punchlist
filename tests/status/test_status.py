"""The run of punch status over fakes: its lines, its status and what it never does."""

import pytest

from punchlist.overview import STORE_NOT_READ
from punchlist.status import NEVER_PULLED, NO_CHANGE, change_line, run, status_lines
from punchlist.store import (
    Change,
    Store,
    StoredList,
    StoreError,
    pulled_store,
    with_added_list,
    with_added_task,
    with_removed_list,
    with_removed_task,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Mark, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.command


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30")),
            ),
            StoredList(TaskList("l2", "Later", ""), (_task("e", "Delta", "10"),)),
        )
    ),
)


def _changed() -> Store:
    """The pulled store with a task added, one deleted, one retitled, one marked done, a task
    list added and one deleted."""
    store = with_retitled_task(_PULLED, 0, 0, "Alpha now")
    store = with_toggled_task(store, 0, 1)
    store = with_removed_task(store, 0, 1)
    store = with_added_task(store, 0, 0, title="Echo", task_id="n-echo", below=True)
    store = with_added_list(store, 0, title="Fresh", list_id="n-fresh", below=True)
    return with_removed_list(store, 2)


class _Run:
    """One run over a fake load that gives a store or fails; it records the lines and the status."""

    def __init__(self, store: Store | StoreError) -> None:
        self.said: list[str] = []
        self.loaded = 0
        self._store = store
        self.status = run(self._load, out=self.said.append)

    def _load(self) -> Store:
        self.loaded += 1
        if isinstance(self._store, StoreError):
            raise self._store
        return self._store


class TestAStoreWithChanges:
    def test_it_prints_one_line_per_change_in_the_order_of_the_changes(self) -> None:
        assert _Run(_changed()).said == [
            "+ Echo (Errands)",
            "~ Alpha now (Errands)",
            "~ Bravo (Errands)",
            "- Charlie (Errands)",
            "+ Fresh (task list)",
            "- Later (task list)",
            "- Delta (Later)",
        ]

    def test_the_status_is_zero(self) -> None:
        assert _Run(_changed()).status == 0

    def test_the_store_is_loaded_once(self) -> None:
        assert _Run(_changed()).loaded == 1


class TestAStoreWithNoChange:
    def test_it_prints_the_one_line_that_says_so(self) -> None:
        assert _Run(_PULLED).said == [NO_CHANGE]

    def test_the_status_is_zero(self) -> None:
        assert _Run(_PULLED).status == 0


class TestAStoreNeverPulled:
    def test_it_prints_the_one_line_that_says_there_is_nothing_to_compare_with(self) -> None:
        store = Store((StoredList(TaskList("l1", "One", ""), (_task("a", "Alpha", "1"),)),))
        assert _Run(store).said == [NEVER_PULLED]

    def test_a_store_file_that_is_missing_is_the_same_empty_store(self) -> None:
        assert _Run(Store()).said == [NEVER_PULLED]

    def test_the_status_is_zero(self) -> None:
        assert _Run(Store()).status == 0


class TestAStoreThatCannotBeRead:
    def test_it_prints_the_one_line_of_its_cause(self) -> None:
        assert _Run(StoreError("no store")).said == [STORE_NOT_READ]

    def test_the_status_is_one(self) -> None:
        assert _Run(StoreError("no store")).status == 1


class TestTheLineOfAChange:
    def test_a_task_is_its_mark_its_title_and_its_task_list_in_brackets(self) -> None:
        assert change_line(Change(Mark.ADDED, "Buy milk", "Errands")) == "+ Buy milk (Errands)"

    def test_a_task_list_names_task_list_in_the_brackets(self) -> None:
        assert change_line(Change(Mark.DELETED, "Later", None)) == "- Later (task list)"

    def test_a_long_title_is_never_cut(self) -> None:
        title = "w" * 500
        assert change_line(Change(Mark.CHANGED, title, "Errands")) == f"~ {title} (Errands)"

    def test_a_title_with_a_line_break_is_on_one_line(self) -> None:
        assert change_line(Change(Mark.CHANGED, "one\ntwo", "Errands")) == "~ one two (Errands)"

    def test_an_empty_title_is_named(self) -> None:
        assert change_line(Change(Mark.ADDED, "", "Errands")) == "+ (no title) (Errands)"

    def test_an_empty_task_list_title_is_named(self) -> None:
        assert change_line(Change(Mark.ADDED, "Echo", "")) == "+ Echo ((no title))"


class TestTheLines:
    def test_a_pulled_store_with_one_change_gives_one_line(self) -> None:
        assert len(status_lines(with_toggled_task(_PULLED, 0, 0))) == 1
