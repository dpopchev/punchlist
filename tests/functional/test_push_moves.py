"""The criterion of S-0057: punch push sends a task moved here, made a subtask or made a top-level
task again.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which moves a task for a POST to its
move method, under the parent and after the sibling its query names, and records every request.
Each scenario runs the command once per class. No test reaches Google or opens a browser.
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
    with_moved_down_task,
    with_outdented_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    hidden: bool = False,
) -> Task:
    """An invented task."""
    return Task(id, title, "", status, None, None, "", parent, position, hidden, ())


_ERRANDS = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020"),
    _task("c", "Charlie", "00000030"),
    _task("d", "Delta", "00000040"),
    _task("d1", "Delta one", "00000010", "d"),
    _task("d2", "Delta two", "00000020", "d"),
)
_HIDDEN = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020", status=TaskStatus.COMPLETED, hidden=True),
    _task("c", "Charlie", "00000030", status=TaskStatus.COMPLETED),
)
_LISTS = {"l1": "Errands"}


def _pulled_store(tasks: tuple[Task, ...]) -> Store:
    """One task list as a pull leaves it: it holds the base of its tasks."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _changed_store() -> Store:
    """The pulled store after Alpha is moved below Bravo, Golf is added below Bravo, Charlie is
    made a subtask of Alpha, Delta one is made a top-level task again and Alpha is retitled, each
    made the way the view makes it."""
    store = _pulled_store(_ERRANDS)
    store = with_moved_down_task(store, 0, _row(store, "a"))
    store = with_added_task(
        store, 0, _row(store, "b"), title="Golf", task_id="local-golf", below=True
    )
    store = with_indented_task(store, 0, _row(store, "c"))
    store = with_outdented_task(store, 0, _row(store, "d1"))
    return with_retitled_task(store, 0, _row(store, "a"), "Alpha now")


_LINES = (
    "+ Golf (Errands)\n"
    "~ Alpha now (Errands)\n"
    "~ Bravo (Errands)\n"
    "~ Charlie (Errands)\n"
    "~ Delta one (Errands)\n"
)
_NO_CHANGE = "No change since the last pull.\n"
_STOPPED = (
    "Push stopped: 2 changes sent, 3 not sent, the first of them ~ Delta one (Errands): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)
_REFUSED = (
    "Nothing pushed: a task both completed and hidden by Google cannot be moved or made a "
    "subtask: Bravo (Errands).\n"
)


def _account(
    tasks: tuple[Task, ...] = _ERRANDS, failing_write: int | None = None
) -> Iterator[Google]:
    """The stand-in holding the account as the last pull stored it."""
    return serving(_LISTS, {"l1": tasks}, failing_write)


@dataclass
class _Pushed:
    """A push and the `punch status` after it, then a push run again, with the stand-in they ran
    against."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]
    again: subprocess.CompletedProcess[str]
    requests_before_again: int

    def writes_of_the_push(self) -> list[tuple[str, str, object]]:
        """The requests of the first push that write, in order."""
        return [r for r in self.google.requests[: self.requests_before_again] if r[0] != "GET"]

    def query_of_the_write(self, number: int) -> dict[str, list[str]]:
        """The query of the write numbered `number`, counted from 0."""
        writes = [i for i, r in enumerate(self.google.requests) if r[0] != "GET"]
        return self.google.query_of(writes[number])


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """A push of the changed store against the stand-in, `punch status` after it and the push run
    again."""
    for google in _account():
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        push = punch("push")
        status = punch("status")
        count = len(google.requests)
        yield _Pushed(google, push, status, punch("push"), count)


class TestAPushOfTasksMovedHere:
    def test_it_prints_the_lines_of_punch_status_and_how_many_it_sent(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.push.stdout == _LINES + "Sent 5 changes to Google.\n"

    def test_the_exit_status_is_zero(self, pushed: _Pushed) -> None:
        assert pushed.push.returncode == 0

    def test_it_sends_the_tasks_made_and_moved_by_their_levels_and_places_then_the_patch(
        self, pushed: _Pushed
    ) -> None:
        assert [(method, path) for method, path, _ in pushed.writes_of_the_push()] == [
            ("POST", tasks_path("l1")),
            ("POST", f"{task_path('l1', 'a')}/move"),
            ("POST", f"{task_path('l1', 'd1')}/move"),
            ("POST", f"{task_path('l1', 'c')}/move"),
            ("PATCH", task_path("l1", "a")),
        ]

    def test_a_task_moved_down_names_the_task_google_made_as_the_sibling_it_follows(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.query_of_the_write(1) == {"previous": ["made-1"]}

    def test_a_subtask_made_top_level_again_names_no_parent_and_its_former_parent_as_previous(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.query_of_the_write(2) == {"previous": ["d"]}

    def test_a_task_made_a_subtask_names_its_parent_and_no_previous_sibling(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.query_of_the_write(3) == {"parent": ["a"]}

    def test_a_move_is_sent_with_no_key_in_its_body(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(f"{task_path('l1', 'a')}/move", "POST") == {}

    def test_the_task_moved_and_retitled_is_patched_with_its_title_alone(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.body_of(task_path("l1", "a")) == {"title": "Alpha now"}

    def test_google_draws_the_top_level_tasks_where_the_view_showed_them(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.titles_under("l1", None) == [
            "Bravo",
            "Golf",
            "Alpha now",
            "Delta",
            "Delta one",
        ]

    def test_google_holds_the_subtask_under_the_task_moved(self, pushed: _Pushed) -> None:
        assert pushed.google.titles_under("l1", "a") == ["Charlie"]

    def test_google_holds_the_subtask_that_stayed_under_its_parent(self, pushed: _Pushed) -> None:
        assert pushed.google.titles_under("l1", "d") == ["Delta two"]

    def test_punch_status_then_says_there_is_no_change(self, pushed: _Pushed) -> None:
        assert pushed.status.stdout == _NO_CHANGE


class TestAPushRunAgain:
    def test_it_says_there_is_no_change_and_ends_with_zero(self, pushed: _Pushed) -> None:
        assert (pushed.again.stdout, pushed.again.returncode) == (_NO_CHANGE, 0)

    def test_it_sends_nothing(self, pushed: _Pushed) -> None:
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

    def test_it_ends_with_the_status_one_after_the_third_write_that_failed(
        self, pushed_twice: _PushedTwice
    ) -> None:
        writes = [
            r for r in pushed_twice.google.requests[: pushed_twice.first_requests] if r[0] != "GET"
        ]
        assert (pushed_twice.first.returncode, len(writes)) == (1, 3)

    def test_a_push_run_again_sends_the_rest_and_nothing_twice(
        self, pushed_twice: _PushedTwice
    ) -> None:
        sent = pushed_twice.google.requests[pushed_twice.first_requests :]
        assert [(method, path) for method, path, _ in sent if method != "GET"] == [
            ("POST", f"{task_path('l1', 'd1')}/move"),
            ("POST", f"{task_path('l1', 'c')}/move"),
            ("PATCH", task_path("l1", "a")),
        ]

    def test_the_push_run_again_ends_with_the_status_zero(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.again.returncode == 0

    def test_google_then_draws_the_top_level_tasks_where_the_view_showed_them(
        self, pushed_twice: _PushedTwice
    ) -> None:
        assert pushed_twice.google.titles_under("l1", None) == [
            "Bravo",
            "Golf",
            "Alpha now",
            "Delta",
            "Delta one",
        ]

    def test_punch_status_then_says_there_is_no_change(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.after.stdout == _NO_CHANGE


@dataclass
class _Refused:
    """A push of a task both completed and hidden by Google that was moved, with its stand-in."""

    google: Google
    push: subprocess.CompletedProcess[str]


@pytest.fixture(scope="class")
def refused(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Refused]:
    """A push of Bravo, completed and hidden at Google, moved below Charlie."""
    store = _pulled_store(_HIDDEN)
    for google in _account(_HIDDEN):
        punch = machine(
            google,
            tmp_path_factory.mktemp("push"),
            with_moved_down_task(store, 0, _row(store, "b")),
        )
        yield _Refused(google, punch("push"))


class TestATaskBothCompletedAndHiddenThatWasMoved:
    def test_its_last_line_names_the_task_and_says_google_cannot_move_it(
        self, refused: _Refused
    ) -> None:
        assert refused.push.stdout.splitlines()[-1] == _REFUSED.strip()

    def test_it_sends_nothing_and_ends_with_the_status_one(self, refused: _Refused) -> None:
        last = refused.push.stdout.splitlines()[-1]
        assert (last, refused.google.writes_made(), refused.push.returncode) == (
            _REFUSED.strip(),
            [],
            1,
        )


@pytest.fixture(scope="class")
def kind_not_built(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Refused]:
    """A push of a store that holds a task moved and a task list renamed."""
    store = _pulled_store(_ERRANDS)
    changed = with_retitled_list(with_moved_down_task(store, 0, _row(store, "a")), 0, "Now")
    for google in _account():
        punch = machine(google, tmp_path_factory.mktemp("push"), changed)
        yield _Refused(google, punch("push"))


class TestAStoreThatAlsoHoldsATaskListRenamed:
    def test_its_last_line_names_the_task_list_renamed_alone(
        self, kind_not_built: _Refused
    ) -> None:
        assert kind_not_built.push.stdout.splitlines()[-1] == (
            "Nothing pushed: sending a task list renamed is not built yet."
        )

    def test_it_sends_nothing_and_ends_with_the_status_one(self, kind_not_built: _Refused) -> None:
        push = kind_not_built.push
        assert (
            push.stdout.splitlines()[-1],
            kind_not_built.google.writes_made(),
            push.returncode,
        ) == (
            "Nothing pushed: sending a task list renamed is not built yet.",
            [],
            1,
        )


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatAPushSendsOfTasksMoved:
    def test_that_a_task_moved_is_moved_at_google_by_its_move_method(self) -> None:
        assert "is moved at Google by its move method" in _README

    def test_that_a_task_moved_past_several_siblings_is_one_request(self) -> None:
        assert "a task moved past several siblings is one request" in _README

    def test_that_two_tasks_that_exchanged_places_are_one_request(self) -> None:
        assert "two tasks that exchanged places are one request" in _README

    def test_that_a_task_made_a_subtask_is_always_moved(self) -> None:
        assert "A task made a subtask or a top-level task again is always moved" in _README

    def test_that_a_task_moved_and_changed_is_moved_first(self) -> None:
        assert "a task both moved and changed is moved first and patched after" in _README

    def test_that_the_count_is_the_count_of_requests(self) -> None:
        assert "is the count of requests, not of the lines of `punch status`" in _README

    def test_the_line_that_refuses_a_task_completed_and_hidden(self) -> None:
        assert f"`{_REFUSED.strip()}`" in _README

    def test_that_google_may_give_other_siblings_new_positions(self) -> None:
        assert "Google may give other siblings new positions" in _README

    def test_that_the_tasks_kept_in_place_take_the_position_google_holds(self) -> None:
        assert "the tasks that stayed in place take the position Google holds them at" in _README

    def test_the_line_of_a_push_with_no_request_to_send(self) -> None:
        assert "prints `Sent 0 changes to Google.`" in _README

    def test_that_a_push_stopped_midway_may_leave_a_task_at_another_place(self) -> None:
        assert "at another place than the view drew it" in _README

    def test_the_line_of_a_kind_not_built_yet_names_a_task_list_renamed(self) -> None:
        assert "`Nothing pushed: sending a task list renamed is not built yet.`" in _README

    def test_that_the_view_says_punch_push_sends_a_task_made_a_subtask(self) -> None:
        assert "`punch push` sends the change, and `punch pull` refuses first" in _README
