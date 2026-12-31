"""The expected of B-0033: punch push sends the deletion of a subtask before the move that makes
its parent a subtask.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which keeps one level of subtasks and
refuses a task that has one made a subtask. Each scenario runs the command once per class. No test
reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, machine, serving, task_path, tasks_path

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_outdented_task,
    with_removed_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_TODAY = pytest.mark.xfail(
    strict=True, reason="B-0033: the move is sent while the subtask deleted here still stands"
)


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ONE_SUBTASK = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020"),
    _task("s", "Bravo Sub", "00000010", "b"),
)
_TWO_SUBTASKS = (*_ONE_SUBTASK, _task("t", "Bravo Sub two", "00000020", "b"))
_NO_CHANGE = "No change since the last pull.\n"


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _removed(store: Store, task_id: str) -> Store:
    return with_removed_task(store, 0, _row(store, task_id))


def _indented(store: Store, task_id: str) -> Store:
    return with_indented_task(store, 0, _row(store, task_id))


def _outdented(store: Store, task_id: str) -> Store:
    return with_outdented_task(store, 0, _row(store, task_id))


def _added_below(store: Store, task_id: str, title: str) -> Store:
    return with_added_task(
        store, 0, _row(store, task_id), title=title, task_id=f"local-{title}", below=True
    )


def _item(store: Store) -> Store:
    """Bravo Sub deleted, then Bravo made a subtask of Alpha."""
    return _indented(_removed(store, "s"), "b")


def _pulled(tasks: tuple[Task, ...]) -> Store:
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))


@dataclass
class _Pushed:
    """A push, the `punch status` after it and a push run again, with the stand-in."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]
    again: subprocess.CompletedProcess[str]

    def writes(self) -> list[tuple[str, str]]:
        """The method and the path of every request that wrote, in order."""
        return [(method, path) for method, path, _ in self.google.writes_made()]


def _pushed(
    folder: Path, tasks: tuple[Task, ...], changed: Store, failing_write: int | None = None
) -> Iterator[_Pushed]:
    for google in serving({"l1": "Errands"}, {"l1": tasks}, failing_write):
        punch = machine(google, folder, changed)
        push = punch("push")
        status = punch("status")
        yield _Pushed(google, push, status, punch("push"))


_MOVE_B = ("POST", f"{task_path('l1', 'b')}/move")
_DELETE_S = ("DELETE", task_path("l1", "s"))


@pytest.fixture(scope="class")
def one(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    store = _item(_pulled(_ONE_SUBTASK))
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store)


class TestASubtaskDeletedAndItsTaskMadeASubtask:
    @_TODAY
    def test_it_says_it_sent_two_changes(self, one: _Pushed) -> None:
        assert one.push.stdout.splitlines()[-1] == "Sent 2 changes to Google."

    @_TODAY
    def test_it_ends_with_the_status_zero(self, one: _Pushed) -> None:
        assert one.push.returncode == 0

    @_TODAY
    def test_it_sends_the_delete_then_the_move(self, one: _Pushed) -> None:
        assert one.writes() == [_DELETE_S, _MOVE_B]

    @_TODAY
    def test_google_holds_the_task_under_its_new_parent(self, one: _Pushed) -> None:
        assert one.google.titles_under("l1", "a") == ["Bravo"]

    @_TODAY
    def test_google_holds_no_subtask_of_the_task_moved(self, one: _Pushed) -> None:
        assert one.google.titles_under("l1", "b") == []

    @_TODAY
    def test_punch_status_then_says_there_is_no_change(self, one: _Pushed) -> None:
        assert one.status.stdout == _NO_CHANGE

    @_TODAY
    def test_a_push_run_again_says_there_is_no_change(self, one: _Pushed) -> None:
        assert one.again.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def stopped(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """The second write, the move, fails once."""
    store = _item(_pulled(_ONE_SUBTASK))
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store, failing_write=2)


class TestAPushStoppedAfterTheDelete:
    @_TODAY
    def test_it_names_the_move_as_not_sent(self, stopped: _Pushed) -> None:
        assert stopped.push.stdout.splitlines()[-1] == (
            "Push stopped: 1 change sent, 1 not sent, the first of them ~ Bravo (Errands): "
            "HTTP 500: Backend Error. Run punch push again to send the rest."
        )

    @_TODAY
    def test_punch_status_then_lists_the_move_alone(self, stopped: _Pushed) -> None:
        assert stopped.status.stdout == "~ Bravo (Errands)\n"

    @_TODAY
    def test_the_push_run_again_sends_the_move_alone(self, stopped: _Pushed) -> None:
        assert stopped.writes() == [_DELETE_S, _MOVE_B, _MOVE_B]

    @_TODAY
    def test_the_push_run_again_ends_with_the_status_zero(self, stopped: _Pushed) -> None:
        assert stopped.again.returncode == 0


@pytest.fixture(scope="class")
def left_and_deleted(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """One subtask deleted, the other made a top-level task, then Bravo made a subtask."""
    store = _outdented(_removed(_pulled(_TWO_SUBTASKS), "s"), "t")
    yield from _pushed(tmp_path_factory.mktemp("push"), _TWO_SUBTASKS, _indented(store, "b"))


class TestOneSubtaskMovedOutAndOneDeleted:
    @_TODAY
    def test_it_sends_the_move_out_the_delete_and_the_move(self, left_and_deleted: _Pushed) -> None:
        assert left_and_deleted.writes() == [
            ("POST", f"{task_path('l1', 't')}/move"),
            _DELETE_S,
            _MOVE_B,
        ]

    @_TODAY
    def test_punch_status_then_says_there_is_no_change(self, left_and_deleted: _Pushed) -> None:
        assert left_and_deleted.status.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def under_added(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """Golf added below Alpha, Bravo Sub deleted, then Bravo made a subtask of Golf."""
    store = _item(_added_below(_pulled(_ONE_SUBTASK), "a", "Golf"))
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store)


class TestATaskMadeASubtaskOfATaskAddedHere:
    @_TODAY
    def test_it_sends_the_insert_the_delete_and_the_move(self, under_added: _Pushed) -> None:
        assert under_added.writes() == [("POST", tasks_path("l1")), _DELETE_S, _MOVE_B]

    @_TODAY
    def test_google_holds_the_task_under_the_task_made(self, under_added: _Pushed) -> None:
        assert under_added.google.titles_under("l1", "made-1") == ["Bravo"]


@pytest.fixture(scope="class")
def former_parent(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """Bravo Sub made a top-level task, then Bravo made a subtask of Alpha."""
    store = _indented(_outdented(_pulled(_ONE_SUBTASK), "s"), "b")
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store)


class TestASubtaskMovedOutAndItsFormerTaskMadeASubtask:
    def test_it_sends_the_move_out_first_and_leaves_no_change(self, former_parent: _Pushed) -> None:
        assert (former_parent.writes(), former_parent.status.stdout) == (
            [("POST", f"{task_path('l1', 's')}/move"), _MOVE_B],
            _NO_CHANGE,
        )


@pytest.fixture(scope="class")
def added_under_former_subtask(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """Bravo Sub made a top-level task, then a subtask added under it."""
    store = _outdented(_pulled(_ONE_SUBTASK), "s")
    store = _indented(_added_below(store, "s", "Kid"), "local-Kid")
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store)


class TestASubtaskAddedUnderATaskThatWasASubtask:
    def test_it_sends_the_move_then_the_insert_and_leaves_no_change(
        self, added_under_former_subtask: _Pushed
    ) -> None:
        pushed = added_under_former_subtask
        assert (pushed.writes(), pushed.status.stdout) == (
            [("POST", f"{task_path('l1', 's')}/move"), ("POST", tasks_path("l1"))],
            _NO_CHANGE,
        )


@pytest.fixture(scope="class")
def parent_deleted(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    store = _removed(_pulled(_ONE_SUBTASK), "b")
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_SUBTASK, store)


class TestATaskDeletedWithItsSubtask:
    def test_it_sends_the_delete_of_the_subtask_first(self, parent_deleted: _Pushed) -> None:
        assert parent_deleted.writes() == [_DELETE_S, ("DELETE", task_path("l1", "b"))]


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhenADeleteGoesSooner:
    @_TODAY
    def test_that_it_goes_right_before_the_move_of_its_task(self) -> None:
        assert "is deleted right before that move" in _README
