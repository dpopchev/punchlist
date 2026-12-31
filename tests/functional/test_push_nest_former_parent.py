"""The expected of B-0049: punch push moves a subtask out of its task before the move that makes
that task a subtask.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store made by the functions of the store module that the view calls, a token and a client
file; the address of the tasks and the address of the renewal point at the stand-in on the loopback
of `google_standin`, which keeps one level of subtasks and refuses a task that has one made a
subtask. Each scenario runs the command once per class. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, machine, serving, task_path

from punchlist.store import (
    Store,
    StoredList,
    load_store,
    pulled_store,
    with_indented_task,
    with_moved_up_task,
    with_outdented_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ONE_PARENT = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020"),
    _task("s", "Bravo Sub", "00000010", "b"),
)
_OTHER_PARENT = (
    _task("a", "Alpha", "00000010"),
    _task("x", "Xray", "00000015"),
    _task("x1", "Xray Sub", "00000050", "x"),
    _task("b", "Bravo", "00000020"),
    _task("s", "Bravo Sub", "00000010", "b"),
)
_CROSSED = (
    _task("q", "Quebec", "00000010"),
    _task("r", "Romeo", "00000020"),
    _task("x", "Xray", "00000030"),
    _task("x1", "Xray Sub", "00000010", "x"),
    _task("y", "Yankee", "00000040"),
    _task("y1", "Yankee Sub", "00000010", "y"),
)
_NO_CHANGE = "No change since the last pull.\n"

_Change = Callable[[Store, int, int], Store]


def _changed(tasks: tuple[Task, ...], *steps: tuple[_Change, str]) -> Store:
    """The task list as a pull leaves it, then each step made on the task of its id."""
    store = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
    for change, task_id in steps:
        row = [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)
        store = change(store, 0, row)
    return store


_IN, _OUT, _UP = with_indented_task, with_outdented_task, with_moved_up_task


def _one_parent() -> Store:
    """Bravo Sub and then Bravo made subtasks of Alpha, Bravo above."""
    return _changed(_ONE_PARENT, (_OUT, "s"), (_UP, "s"), (_IN, "s"), (_IN, "b"), (_UP, "b"))


def _other_parent() -> Store:
    """Bravo Sub made a subtask of Alpha, then Bravo a subtask of Xray."""
    return _changed(_OTHER_PARENT, (_OUT, "s"), (_UP, "s"), (_UP, "s"), (_IN, "s"), (_IN, "b"))


def _crossed() -> Store:
    """Yankee, then Xray Sub, made subtasks of Quebec; Xray, then Yankee Sub, of Romeo."""
    return _changed(
        _CROSSED,
        (_OUT, "y1"),
        (_UP, "y"),
        (_UP, "y"),
        (_IN, "y"),
        (_OUT, "x1"),
        (_UP, "x1"),
        (_UP, "x1"),
        (_IN, "x1"),
        (_IN, "x"),
        (_IN, "y1"),
    )


def _drawn(folder: Path) -> list[str]:
    """The titles in the order the view draws them from the store file."""
    store = load_store(
        folder / "state" / "store.json", read_text=lambda path: path.read_text(encoding="utf-8")
    )
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


@dataclass
class _Pushed:
    """A push, what was read after it, and a push run again, with the stand-in."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]
    drawn: list[str]
    again: subprocess.CompletedProcess[str]

    def moves(self) -> list[str]:
        """The path of every request that wrote, in order."""
        return [path for _, path, _ in self.google.writes_made()]

    def under(self, parent: str | None) -> list[str]:
        """The titles Google holds under the parent, in the order it draws them."""
        return self.google.titles_under("l1", parent)


def _pushed(
    folder: Path, tasks: tuple[Task, ...], store: Store, failing_write: int | None = None
) -> Iterator[_Pushed]:
    for google in serving({"l1": "Errands"}, {"l1": tasks}, failing_write):
        punch = machine(google, folder, store)
        push = punch("push")
        status = punch("status")
        drawn = _drawn(folder)
        yield _Pushed(google, push, status, drawn, punch("push"))


def _move(task_id: str) -> str:
    return f"{task_path('l1', task_id)}/move"


@pytest.fixture(scope="class")
def one_parent(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_PARENT, _one_parent())


@pytest.mark.xfail(strict=True, reason="B-0049")
class TestATaskAndItsSubtaskMadeSubtasksOfOneTask:
    def test_it_ends_with_the_status_zero(self, one_parent: _Pushed) -> None:
        assert one_parent.push.returncode == 0

    def test_it_moves_the_subtask_out_first(self, one_parent: _Pushed) -> None:
        assert one_parent.moves() == [_move("s"), _move("b")]

    def test_google_holds_both_in_the_order_of_the_view(self, one_parent: _Pushed) -> None:
        assert one_parent.under("a") == ["Bravo", "Bravo Sub"]

    def test_punch_status_then_says_there_is_no_change(self, one_parent: _Pushed) -> None:
        assert one_parent.status.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def other_parent(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    yield from _pushed(tmp_path_factory.mktemp("push"), _OTHER_PARENT, _other_parent())


@pytest.mark.xfail(strict=True, reason="B-0049")
class TestATaskMadeASubtaskAfterItsSubtaskWentUnderAnother:
    def test_it_ends_with_the_status_zero(self, other_parent: _Pushed) -> None:
        assert other_parent.push.returncode == 0

    def test_it_moves_the_subtask_out_first(self, other_parent: _Pushed) -> None:
        assert other_parent.moves() == [_move("s"), _move("b")]

    def test_google_holds_the_task_under_its_new_parent(self, other_parent: _Pushed) -> None:
        assert other_parent.under("x") == ["Xray Sub", "Bravo"]

    def test_punch_status_then_says_there_is_no_change(self, other_parent: _Pushed) -> None:
        assert other_parent.status.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def crossed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    yield from _pushed(tmp_path_factory.mktemp("push"), _CROSSED, _crossed())


@pytest.mark.xfail(strict=True, reason="B-0049")
class TestTwoTasksWhoseSubtasksWaitForEachOther:
    def test_it_ends_with_the_status_zero(self, crossed: _Pushed) -> None:
        assert crossed.push.returncode == 0

    def test_google_holds_the_first_pair_in_the_order_of_the_view(self, crossed: _Pushed) -> None:
        assert crossed.under("q") == ["Yankee", "Xray Sub"]

    def test_google_holds_the_second_pair_in_the_order_of_the_view(self, crossed: _Pushed) -> None:
        assert crossed.under("r") == ["Xray", "Yankee Sub"]

    def test_punch_status_then_says_there_is_no_change(self, crossed: _Pushed) -> None:
        assert crossed.status.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def stopped(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """The second write, the move of Bravo, fails once."""
    yield from _pushed(tmp_path_factory.mktemp("push"), _ONE_PARENT, _one_parent(), 2)


class TestAPushStoppedAfterTheSubtaskMovedOut:
    def test_the_view_still_draws_the_order_it_drew(self, stopped: _Pushed) -> None:
        assert stopped.drawn == ["Alpha", "Bravo", "Bravo Sub"]

    @pytest.mark.xfail(strict=True, reason="B-0049")
    def test_the_push_run_again_ends_with_the_status_zero(self, stopped: _Pushed) -> None:
        assert stopped.again.returncode == 0

    @pytest.mark.xfail(strict=True, reason="B-0049")
    def test_google_ends_in_the_order_of_the_view(self, stopped: _Pushed) -> None:
        assert stopped.under("a") == ["Bravo", "Bravo Sub"]
