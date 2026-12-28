"""The criterion of S-0055: punch push sends the title, the notes, the due date and the status of a
task changed here.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at a stand-in on the loopback. The stand-in holds the task lists and tasks of an invented
account, answers a read with what it holds, answers a PATCH of a task by changing that task and
giving it back whole, as Google answers, and records the method, the path and the body of every
request. Each scenario runs the command once per class. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from google_standin import Google, machine, serving, task_path

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_list,
    with_added_task,
    with_dated_task,
    with_indented_task,
    with_moved_down_task,
    with_noted_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, due_of_day
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_DONE_BEFORE = "2026-12-01T09:00:00.000Z"
_DUE = due_of_day(date(2027, 1, 15))


def _task(
    id: str,
    title: str,
    position: str,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    completed: str | None = None,
) -> Task:
    """An invented task; a completed one is hidden, as Google hides what its own clients clear."""
    hidden = status is TaskStatus.COMPLETED
    return Task(id, title, "", status, None, completed, "", None, position, hidden, ())


_ERRANDS = (
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20"),
    _task("c", "Charlie", "30"),
    _task("d", "Delta", "40"),
)
_LATER = (
    _task("f", "Foxtrot", "10"),
    _task("e", "Echo", "20", TaskStatus.COMPLETED, _DONE_BEFORE),
)


def _pulled_store() -> Store:
    """Two task lists as a pull leaves them: each holds the base of its tasks."""
    return pulled_store(
        Store(),
        Store(
            (
                StoredList(TaskList("l1", "Errands", ""), _ERRANDS),
                StoredList(TaskList("l2", "Later", ""), _LATER),
            )
        ),
    )


def _changed_store() -> Store:
    """The pulled store after a title, notes and a due date edited, a task marked done and a
    completed, hidden task opened again, each made the way the view makes it."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha now")
    store = with_noted_task(store, 0, 1, "Call first")
    store = with_dated_task(store, 0, 2, _DUE)
    store = with_toggled_task(store, 0, 3)
    return with_toggled_task(store, 1, 1)


_LINES = (
    "~ Alpha now (Errands)\n"
    "~ Bravo (Errands)\n"
    "~ Charlie (Errands)\n"
    "~ Delta (Errands)\n"
    "~ Echo (Later)\n"
)
_NO_CHANGE = "No change since the last pull.\n"
_STOPPED = (
    "Push stopped: 2 changes sent, 3 not sent, the first of them ~ Charlie (Errands): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)


def _path(list_id: str, task_id: str) -> str:
    """The path of one task at the stand-in."""
    return task_path(list_id, task_id)


def _serving(failing_write: int | None = None) -> Iterator[Google]:
    """The stand-in holding the account as the last pull stored it, served on the loopback."""
    return serving({"l1": "Errands", "l2": "Later"}, {"l1": _ERRANDS, "l2": _LATER}, failing_write)


@dataclass
class _Pushed:
    """A push and the `punch status` after it, with the stand-in they ran against."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """A push of the changed store against the stand-in, and `punch status` after it."""
    for google in _serving():
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        yield _Pushed(google, punch("push"), punch("status"))


class TestAPushOfTasksChangedHere:
    def test_it_prints_the_lines_of_punch_status_and_how_many_it_sent(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.push.stdout == _LINES + "Sent 5 changes to Google.\n"

    def test_the_exit_status_is_zero(self, pushed: _Pushed) -> None:
        assert pushed.push.returncode == 0

    def test_it_sends_each_changed_task_once(self, pushed: _Pushed) -> None:
        assert pushed.google.patches() == [
            _path("l1", "a"),
            _path("l1", "b"),
            _path("l1", "c"),
            _path("l1", "d"),
            _path("l2", "e"),
        ]

    def test_the_retitled_task_is_sent_with_its_title(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(_path("l1", "a")) == {"title": "Alpha now"}

    def test_the_task_given_notes_is_sent_with_its_notes(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(_path("l1", "b")) == {"notes": "Call first"}

    def test_the_task_given_a_due_date_is_sent_with_its_due_date(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(_path("l1", "c")) == {"due": _DUE}

    def test_the_task_marked_done_is_sent_with_its_status_alone(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(_path("l1", "d")) == {"status": "completed"}

    def test_the_task_opened_again_is_sent_open_with_no_completed_time(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.body_of(_path("l2", "e")) == {
            "status": "needsAction",
            "completed": None,
        }

    def test_punch_status_then_says_there_is_no_change(self, pushed: _Pushed) -> None:
        assert pushed.status.stdout == _NO_CHANGE


@dataclass
class _PushedTwice:
    """A push that stopped midway and the `punch status` after it, then a push run again and the
    `punch status` after that, with the stand-in they ran against."""

    google: Google
    first: subprocess.CompletedProcess[str]
    between: subprocess.CompletedProcess[str]
    first_requests: int
    again: subprocess.CompletedProcess[str]
    after: subprocess.CompletedProcess[str]

    def first_ended_with_one_after_writes(self, count: int) -> bool:
        """Whether the first push ended with the status 1 after that many PATCH requests."""
        sent_first = len(self.google.patches()) - len(self.google.patches(self.first_requests))
        return self.first.returncode == 1 and sent_first == count


@pytest.fixture(scope="class")
def pushed_twice(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_PushedTwice]:
    """A push against a stand-in that fails the third write, `punch status`, the push run again
    and `punch status` once more."""
    for google in _serving(failing_write=3):
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        first = punch("push")
        between = punch("status")
        count = len(google.requests)
        yield _PushedTwice(google, first, between, count, punch("push"), punch("status"))


class TestAPushThatFailsMidway:
    def test_it_says_in_one_line_how_many_were_sent_and_how_many_not(
        self, pushed_twice: _PushedTwice
    ) -> None:
        assert pushed_twice.first.stdout == _LINES + _STOPPED

    def test_it_ends_with_the_status_one_after_the_write_that_failed(
        self, pushed_twice: _PushedTwice
    ) -> None:
        assert pushed_twice.first_ended_with_one_after_writes(3)

    def test_the_store_keeps_what_was_sent_as_sent(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.between.stdout == (
            "~ Charlie (Errands)\n~ Delta (Errands)\n~ Echo (Later)\n"
        )

    def test_a_push_run_again_sends_the_rest(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.google.patches(pushed_twice.first_requests) == [
            _path("l1", "c"),
            _path("l1", "d"),
            _path("l2", "e"),
        ]

    def test_the_push_run_again_ends_with_the_status_zero(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.again.returncode == 0

    def test_punch_status_then_says_there_is_no_change(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.after.stdout == _NO_CHANGE


@dataclass
class _Refused:
    """A push over a store that holds a change of a kind it cannot send yet, by that kind."""

    kind: str
    google: Google
    push: subprocess.CompletedProcess[str]

    @property
    def line(self) -> str:
        """The one line that names the kind as not built yet."""
        return f"Nothing pushed: sending {self.kind} is not built yet."

    def refused_with_one_and_no_write(self) -> bool:
        """Whether the push ended on its line with the status 1 and asked the stand-in nothing but
        reads; a push refused for another reason, as the sending not built, is not this refusal."""
        reads_alone = all(method == "GET" for method, _, _ in self.google.requests)
        last = self.push.stdout.splitlines()[-1:]
        return last == [self.line] and self.push.returncode == 1 and reads_alone


_OTHER_KINDS: dict[str, Callable[[Store], Store]] = {
    "a task added": lambda store: with_added_task(
        store, 0, 0, title="Golf", task_id="local-golf", below=True
    ),
    "a task deleted": lambda store: with_removed_task(store, 1, 0),
    "a task moved": lambda store: with_moved_down_task(store, 0, 0),
    "a task made a subtask or a top-level task again": lambda store: with_indented_task(
        store, 0, 1
    ),
    "a task list added": lambda store: with_added_list(
        store, 1, title="Fresh", list_id="local-fresh", below=True
    ),
    "a task list renamed": lambda store: with_retitled_list(store, 1, "Later on"),
    "a task list deleted": lambda store: with_removed_list(store, 1),
}


@pytest.fixture(scope="class", params=list(_OTHER_KINDS))
def refused(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Refused]:
    """A push of the changed store with one change of another kind made too, by its kind."""
    kind: str = request.param
    for google in _serving():
        store = _OTHER_KINDS[kind](_changed_store())
        punch = machine(google, tmp_path_factory.mktemp("push"), store)
        yield _Refused(kind, google, punch("push"))


class TestAStoreThatAlsoHoldsAChangeOfAnotherKind:
    def test_its_last_line_says_which_kind_is_not_built_yet(self, refused: _Refused) -> None:
        assert refused.push.stdout.splitlines()[-1:] == [refused.line]

    def test_it_sends_nothing_and_ends_with_the_status_one(self, refused: _Refused) -> None:
        assert refused.refused_with_one_and_no_write()


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatAPushSends:
    def test_that_punch_push_sends_the_changes_made_here(self) -> None:
        assert "`punch push` sends to Google the changes made on this machine" in _README

    def test_the_line_of_a_push_that_sent_every_change(self) -> None:
        assert "`Sent 5 changes to Google.`" in _README

    def test_the_line_of_a_push_stopped_midway(self) -> None:
        assert f"`{_STOPPED.strip()}`" in _README

    def test_the_line_of_a_kind_not_built_yet(self) -> None:
        assert "`Nothing pushed: sending a task added is not built yet.`" in _README

    def test_a_task_opened_again_is_sent_with_no_completed_time(self) -> None:
        assert "a task opened again is sent open with no completed time" in _README

    def test_the_hidden_flag_is_never_sent(self) -> None:
        assert "The hidden flag is never sent" in _README

    def test_a_store_not_saved_after_a_send_asks_for_a_pull(self) -> None:
        assert "the next push will ask for a pull first" in _README

    def test_a_task_marked_done_here_takes_the_time_google_sets(self) -> None:
        assert "until `punch push` sends it and takes the time Google sets" in _README

    def test_a_task_marked_here_is_sent_by_punch_push(self) -> None:
        assert "`punch push` sends the status of a task" in _README

    def test_the_title_of_a_task_list_is_not_sent_yet(self) -> None:
        assert "`punch push` sends the title of a task and no title of a task list yet" in _README
