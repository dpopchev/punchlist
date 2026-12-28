"""The criterion of S-0056: punch push sends a task added here and deletes at Google a task deleted
here.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which makes a task of the id `made-N`
for a POST, under the parent and after the sibling its query names, deletes a task with its
subtasks for a DELETE and records every request. Each scenario runs the command once per class.
No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import Google, Punch, machine, serving, task_path, tasks_path

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ERRANDS = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020"),
    _task("c", "Charlie", "00000030"),
    _task("d", "Delta", "00000040"),
    _task("d1", "Delta one", "00000010", "d"),
    _task("d2", "Delta two", "00000020", "d"),
)
_LATER = (_task("f", "Foxtrot", "00000010"),)
_LISTS = {"l1": "Errands", "l2": "Later"}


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
    """The pulled store after Charlie is retitled, Delta is deleted with its two subtasks and
    Bravo is deleted, Golf is added below Alpha and Hotel below Golf and made its subtask, and
    India is added above Foxtrot, each made the way the view makes it."""
    store = with_retitled_task(_pulled_store(), 0, 2, "Charlie now")
    store = with_removed_task(store, 0, 3)
    store = with_removed_task(store, 0, 1)
    store = with_added_task(store, 0, 0, title="Golf", task_id="local-golf", below=True)
    store = with_added_task(store, 0, 1, title="Hotel", task_id="local-hotel", below=True)
    store = with_indented_task(store, 0, 2)
    return with_added_task(store, 1, 0, title="India", task_id="local-india", below=False)


_LINES = (
    "+ Golf (Errands)\n"
    "+ Hotel (Errands)\n"
    "~ Charlie now (Errands)\n"
    "- Bravo (Errands)\n"
    "- Delta (Errands)\n"
    "- Delta one (Errands)\n"
    "- Delta two (Errands)\n"
    "+ India (Later)\n"
)
_NO_CHANGE = "No change since the last pull.\n"
_STOPPED = (
    "Push stopped: 2 changes sent, 6 not sent, the first of them ~ Charlie now (Errands): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)
_STOPPED_AT_AN_ADD = (
    "Push stopped: 0 changes sent, 2 not sent, the first of them + Golf (Errands): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)


def _account(failing_write: int | None = None) -> Iterator[Google]:
    """The stand-in holding the account as the last pull stored it."""
    return serving(_LISTS, {"l1": _ERRANDS, "l2": _LATER}, failing_write)


@dataclass
class _Pushed:
    """A push and the `punch status` after it, then a push run again, with the stand-in they ran
    against."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]
    again: subprocess.CompletedProcess[str]
    requests_before_again: int

    def requests_of_the_push(self) -> list[tuple[str, str, object]]:
        """The requests of the first push that write, in order."""
        return [r for r in self.google.requests[: self.requests_before_again] if r[0] != "GET"]


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """A push of the changed store against the stand-in, `punch status` after it and the push
    run again."""
    for google in _account():
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        push = punch("push")
        status = punch("status")
        count = len(google.requests)
        yield _Pushed(google, push, status, punch("push"), count)


def _first_write(google: Google) -> int:
    """The index of the first request that writes, counted from 0."""
    return next(i for i, (method, _, _) in enumerate(google.requests) if method != "GET")


class TestAPushOfTasksAddedAndDeletedHere:
    def test_it_prints_the_lines_of_punch_status_and_how_many_it_sent(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.push.stdout == _LINES + "Sent 8 changes to Google.\n"

    def test_the_exit_status_is_zero(self, pushed: _Pushed) -> None:
        assert pushed.push.returncode == 0

    def test_it_sends_the_requests_in_the_order_of_the_lines(self, pushed: _Pushed) -> None:
        assert [(method, path) for method, path, _ in pushed.requests_of_the_push()] == [
            ("POST", tasks_path("l1")),
            ("POST", tasks_path("l1")),
            ("PATCH", task_path("l1", "c")),
            ("DELETE", task_path("l1", "b")),
            ("DELETE", task_path("l1", "d1")),
            ("DELETE", task_path("l1", "d2")),
            ("DELETE", task_path("l1", "d")),
            ("POST", tasks_path("l2")),
        ]

    def test_a_task_added_among_others_names_the_sibling_it_follows(self, pushed: _Pushed) -> None:
        assert pushed.google.query_of(_first_write(pushed.google)) == {"previous": ["a"]}

    def test_a_task_added_under_a_task_added_names_the_id_google_made_for_its_parent(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.query_of(_first_write(pushed.google) + 1) == {"parent": ["made-1"]}

    def test_a_task_added_above_the_first_names_no_parent_and_no_sibling(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.query_of(_first_write(pushed.google) + 7) == {}

    def test_a_task_added_is_sent_with_its_title_alone(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(tasks_path("l1"), "POST") == {"title": "Hotel"}

    def test_a_task_deleted_is_sent_with_no_body(self, pushed: _Pushed) -> None:
        assert ("DELETE", task_path("l1", "b"), None) in pushed.google.requests

    def test_google_draws_the_task_added_where_the_view_showed_it(self, pushed: _Pushed) -> None:
        assert pushed.google.titles_under("l1", None) == ["Alpha", "Golf", "Charlie now"]

    def test_google_holds_the_subtask_under_the_task_added(self, pushed: _Pushed) -> None:
        assert pushed.google.titles_under("l1", "made-1") == ["Hotel"]

    def test_google_no_longer_holds_the_tasks_deleted(self, pushed: _Pushed) -> None:
        assert [str(task["id"]) for task in pushed.google.tasks["l1"]] == [
            "a",
            "c",
            "made-1",
            "made-2",
        ]

    def test_punch_status_then_says_there_is_no_change(self, pushed: _Pushed) -> None:
        assert pushed.status.stdout == _NO_CHANGE


class TestAPushRunAgain:
    def test_it_says_there_is_no_change_and_ends_with_zero(self, pushed: _Pushed) -> None:
        assert (pushed.again.stdout, pushed.again.returncode) == (_NO_CHANGE, 0)

    def test_it_sends_nothing_and_makes_no_second_task(self, pushed: _Pushed) -> None:
        assert len(pushed.google.requests) == pushed.requests_before_again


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
        """Whether the first push ended with the status 1 after that many requests that write;
        a push refused before it sent anything is not this stop."""
        writes = [r for r in self.google.requests[: self.first_requests] if r[0] != "GET"]
        return self.first.returncode == 1 and len(writes) == count


@pytest.fixture(scope="class")
def pushed_twice(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_PushedTwice]:
    """A push against a stand-in that fails the third write, `punch status`, the push run again
    and `punch status` once more."""
    for google in _account(failing_write=3):
        punch: Punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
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
            "~ Charlie now (Errands)\n"
            "- Bravo (Errands)\n"
            "- Delta (Errands)\n"
            "- Delta one (Errands)\n"
            "- Delta two (Errands)\n"
            "+ India (Later)\n"
        )

    def test_a_push_run_again_sends_the_rest_and_makes_no_second_task(
        self, pushed_twice: _PushedTwice
    ) -> None:
        sent = pushed_twice.google.requests[pushed_twice.first_requests :]
        assert [(method, path) for method, path, _ in sent if method != "GET"] == [
            ("PATCH", task_path("l1", "c")),
            ("DELETE", task_path("l1", "b")),
            ("DELETE", task_path("l1", "d1")),
            ("DELETE", task_path("l1", "d2")),
            ("DELETE", task_path("l1", "d")),
            ("POST", tasks_path("l2")),
        ]

    def test_the_push_run_again_ends_with_the_status_zero(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.again.returncode == 0

    def test_punch_status_then_says_there_is_no_change(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.after.stdout == _NO_CHANGE


@dataclass
class _Refused:
    """A push over a store that holds a task list renamed too, with the stand-in it ran against."""

    google: Google
    push: subprocess.CompletedProcess[str]

    def line_is_the_kind_not_built_yet(self) -> bool:
        """Whether the last line of the push names a task list renamed as not built yet."""
        last = self.push.stdout.splitlines()[-1:]
        return last == ["Nothing pushed: sending a task list renamed is not built yet."]

    def refused_with_one_and_no_write(self) -> bool:
        """Whether the push ended on that line with the status 1 and asked the stand-in nothing
        but reads; a push refused for another reason is not this refusal."""
        reads_alone = self.google.writes_made() == []
        return self.line_is_the_kind_not_built_yet() and self.push.returncode == 1 and reads_alone


@pytest.fixture(scope="class")
def refused(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Refused]:
    """A push of the changed store with a task list renamed made too."""
    for google in _account():
        punch = machine(
            google, tmp_path_factory.mktemp("push"), with_retitled_list(_changed_store(), 1, "Now")
        )
        yield _Refused(google, punch("push"))


class TestAStoreThatAlsoHoldsATaskListRenamed:
    def test_its_last_line_says_a_task_list_renamed_is_not_built_yet(
        self, refused: _Refused
    ) -> None:
        assert refused.line_is_the_kind_not_built_yet()

    def test_it_sends_nothing_and_makes_no_task_and_ends_with_the_status_one(
        self, refused: _Refused
    ) -> None:
        assert refused.refused_with_one_and_no_write()


@dataclass
class _StoppedAtATaskAdded:
    """A push of Golf and a subtask Hotel added, whose first write fails, with its stand-in."""

    google: Google
    push: subprocess.CompletedProcess[str]


@pytest.fixture(scope="class")
def stopped_at_a_task_added(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[_StoppedAtATaskAdded]:
    """A push of two tasks added whose first request fails."""
    for google in _account(failing_write=1):
        store = with_added_task(
            _pulled_store(), 0, 0, title="Golf", task_id="local-golf", below=True
        )
        store = with_added_task(store, 0, 1, title="Hotel", task_id="local-hotel", below=True)
        punch = machine(google, tmp_path_factory.mktemp("push"), with_indented_task(store, 0, 2))
        yield _StoppedAtATaskAdded(google, punch("push"))


class TestAPushThatFailsAtATaskAdded:
    def test_it_names_the_task_added_with_its_mark_as_the_first_not_sent(
        self, stopped_at_a_task_added: _StoppedAtATaskAdded
    ) -> None:
        assert stopped_at_a_task_added.push.stdout.splitlines()[-1] == _STOPPED_AT_AN_ADD.strip()

    def test_it_ends_with_the_status_one(
        self, stopped_at_a_task_added: _StoppedAtATaskAdded
    ) -> None:
        assert stopped_at_a_task_added.push.returncode == 1


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatAPushSendsOfTasksAddedAndDeleted:
    def test_that_a_task_added_here_is_made_at_google_in_its_task_list(self) -> None:
        assert "A task added here is made at Google in its task list" in _README

    def test_that_the_store_takes_the_id_google_gives_the_task(self) -> None:
        assert "the store takes the id Google gives it" in _README

    def test_that_a_subtask_is_sent_after_its_parent(self) -> None:
        assert "A subtask added under a task added here is sent after its parent" in _README

    def test_that_a_task_deleted_here_is_deleted_at_google(self) -> None:
        assert "A task deleted here is deleted at Google" in _README

    def test_that_a_task_deleted_with_its_subtasks_is_one_delete_each(self) -> None:
        assert "one delete for each, the subtasks before their task" in _README

    def test_that_a_task_gone_at_google_is_taken_as_deleted(self) -> None:
        assert "is already gone, 404 or 410, is taken as deleted" in _README

    def test_that_a_push_run_again_makes_no_second_task(self) -> None:
        assert "a push run again sends nothing and makes no second task" in _README

    def test_the_line_of_a_kind_not_built_yet_names_a_task_list_renamed(self) -> None:
        assert "`Nothing pushed: sending a task list renamed is not built yet.`" in _README

    def test_the_line_of_a_push_stopped_at_a_task_added(self) -> None:
        assert f"`{_STOPPED_AT_AN_ADD.strip()}`" in _README

    def test_that_a_task_added_is_made_at_google_by_punch_push(self) -> None:
        assert "and `punch push` makes it at Google" in _README

    def test_that_a_task_deleted_is_deleted_by_punch_push(self) -> None:
        assert "`punch push` deletes a task deleted here at Google" in _README
