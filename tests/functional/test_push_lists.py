"""The criterion of S-0049: punch push sends the changes made on this machine to Google, every kind
at once, task lists included, and is refused while Google holds changes not yet pulled.

The real command runs in a subprocess with HOME and every path inside a temporary folder, over an
invented store, a token and a client file; the address of the tasks and the address of the renewal
point at the stand-in on the loopback of `google_standin`, which makes, renames and deletes a task
list, keeps its first task list as the default one, and records every request. Each scenario runs
the command once per class. The dry run, the refusal while Google holds a change not yet pulled
and the line of no login hold for such a store since S-0054; the other classes are the sending.
No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from google_standin import LISTS, Google, list_path, machine, serving, task_path, tasks_path

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    store_to_text,
    with_added_list,
    with_added_task,
    with_indented_task,
    with_moved_down_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_LISTS = {"l1": "Errands", "l2": "Later", "l3": "Old"}
_TASKS = {
    "l1": (
        _task("a", "Alpha", "00000010"),
        _task("b", "Bravo", "00000020"),
        _task("c", "Charlie", "00000030"),
    ),
    "l2": (_task("e", "Delta", "00000010"),),
    "l3": (_task("f", "Echo", "00000010"), _task("g", "Foxtrot", "00000020")),
}


def _pulled_store() -> Store:
    """The three task lists as a pull leaves them: each holds the base of its tasks."""
    read = Store(
        tuple(StoredList(TaskList(key, title, ""), _TASKS[key]) for key, title in _LISTS.items())
    )
    return pulled_store(Store(), read)


def _row(store: Store, list_index: int, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    tasks = store.lists[list_index].tasks
    return [task.id for task, _ in arranged_tasks(tasks)].index(task_id)


def _changed_store() -> Store:
    """The pulled store after a change of every kind, each made the way the view makes it.

    In Errands Alpha is moved below Bravo, Golf is added below it, Alpha is retitled and Charlie
    is deleted; Fresh is added below Errands with Hotel and its subtask India; Later is renamed and
    Delta in it retitled; Old is deleted with its two tasks.
    """
    store = _pulled_store()
    store = with_moved_down_task(store, 0, _row(store, 0, "a"))
    store = with_added_task(
        store, 0, _row(store, 0, "a"), title="Golf", task_id="local-golf", below=True
    )
    store = with_retitled_task(store, 0, _row(store, 0, "a"), "Alpha now")
    store = with_removed_task(store, 0, _row(store, 0, "c"))
    store = with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)
    store = with_added_task(store, 1, 0, title="Hotel", task_id="local-hotel", below=True)
    store = with_added_task(store, 1, 0, title="India", task_id="local-india", below=True)
    store = with_indented_task(store, 1, 1)
    store = with_retitled_list(store, 2, "Later on")
    store = with_retitled_task(store, 2, 0, "Delta now")
    return with_removed_list(store, 3)


_LINES = (
    "+ Golf (Errands)\n"
    "~ Alpha now (Errands)\n"
    "~ Bravo (Errands)\n"
    "- Charlie (Errands)\n"
    "+ Fresh (task list)\n"
    "+ Hotel (Fresh)\n"
    "+ India (Fresh)\n"
    "~ Later on (task list)\n"
    "~ Delta now (Later on)\n"
    "- Old (task list)\n"
    "- Echo (Old)\n"
    "- Foxtrot (Old)\n"
)
_WRITES = [
    ("POST", f"{task_path('l1', 'a')}/move"),
    ("POST", tasks_path("l1")),
    ("PATCH", task_path("l1", "a")),
    ("DELETE", task_path("l1", "c")),
    ("POST", LISTS),
    ("POST", tasks_path("list-made-1")),
    ("POST", tasks_path("list-made-1")),
    ("PATCH", list_path("l2")),
    ("PATCH", task_path("l2", "e")),
    ("DELETE", list_path("l3")),
]
_NO_CHANGE = "No change since the last pull.\n"
_PULL_FIRST = "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first.\n"
_NO_LOGIN = "No login is stored. Run punch login first.\n"
_STOPPED = (
    "Push stopped: 6 changes sent, 4 not sent, the first of them + India (Fresh): "
    "HTTP 500: Backend Error. Run punch push again to send the rest.\n"
)
_DEFAULT_REFUSED = (
    "Nothing pushed: the default task list of Google cannot be deleted: Errands (task list)."
)


def _account(failing_write: int | None = None) -> Iterator[Google]:
    """The stand-in holding the account as the last pull stored it, Errands its default list."""
    return serving(_LISTS, dict(_TASKS), failing_write)


@dataclass
class _Run:
    """One run of `punch push` and what it left: the stand-in, the store file before and after."""

    google: Google
    push: subprocess.CompletedProcess[str]
    before: str
    after: str

    def writes(self) -> list[tuple[str, str]]:
        """The method and the path of each request that writes, in order."""
        return [(method, path) for method, path, _ in self.google.writes_made()]

    def last_line(self) -> str:
        """The last line the push printed, empty for none."""
        lines = self.push.stdout.splitlines()
        return lines[-1] if lines else ""


@dataclass
class _Pushed:
    """A push of every kind of change, `punch status` after it and the push run again."""

    google: Google
    push: subprocess.CompletedProcess[str]
    status: subprocess.CompletedProcess[str]
    again: subprocess.CompletedProcess[str]
    requests_before_again: int

    def writes_of_the_push(self) -> list[tuple[str, str]]:
        """The method and the path of each request of the first push that writes, in order."""
        requests = self.google.requests[: self.requests_before_again]
        return [(method, path) for method, path, _ in requests if method != "GET"]


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Pushed]:
    """A push of the store changed in every kind against the stand-in, `punch status` after it and
    the push run again."""
    for google in _account():
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        push = punch("push")
        status = punch("status")
        count = len(google.requests)
        yield _Pushed(google, push, status, punch("push"), count)


class TestAPushOfEveryKindOfChange:
    def test_it_prints_the_lines_of_punch_status_and_how_many_it_sent(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.push.stdout == _LINES + "Sent 10 changes to Google.\n"

    def test_the_exit_status_is_zero(self, pushed: _Pushed) -> None:
        assert pushed.push.returncode == 0

    def test_it_sends_each_change_task_list_by_task_list_and_the_deleted_one_last(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.writes_of_the_push() == _WRITES

    def test_the_task_list_added_is_made_with_its_title_alone(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(LISTS, "POST") == {"title": "Fresh"}

    def test_the_task_list_renamed_is_sent_with_its_title_alone(self, pushed: _Pushed) -> None:
        assert pushed.google.body_of(list_path("l2")) == {"title": "Later on"}

    def test_the_subtask_is_made_under_the_task_google_made_in_the_task_list_google_made(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.titles_under("list-made-1", "made-2") == ["India"]

    def test_google_holds_the_task_lists_with_their_titles_and_no_deleted_one(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.lists == {"l1": "Errands", "l2": "Later on", "list-made-1": "Fresh"}

    def test_google_draws_the_tasks_of_errands_where_the_view_showed_them(
        self, pushed: _Pushed
    ) -> None:
        assert pushed.google.titles_under("l1", None) == ["Bravo", "Alpha now", "Golf"]

    def test_punch_status_then_says_there_is_no_change(self, pushed: _Pushed) -> None:
        assert pushed.status.stdout == _NO_CHANGE


class TestAPushOfEveryKindRunAgain:
    def test_it_says_there_is_no_change_and_ends_with_zero(self, pushed: _Pushed) -> None:
        assert (pushed.again.stdout, pushed.again.returncode) == (_NO_CHANGE, 0)

    def test_it_sends_nothing_and_makes_no_second_task_list(self, pushed: _Pushed) -> None:
        assert len(pushed.google.requests) == pushed.requests_before_again


@pytest.fixture(scope="class")
def dry_run(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """A dry run of the store changed in every kind, with the store file before and after."""
    for google in _account():
        folder = tmp_path_factory.mktemp("push")
        punch = machine(google, folder, _changed_store())
        push = punch("push", "--dry-run")
        after = (folder / "state" / "store.json").read_text(encoding="utf-8")
        yield _Run(google, push, store_to_text(_changed_store()), after)


class TestADryRunOfEveryKindOfChange:
    def test_it_prints_the_same_lines_and_ends_with_zero(self, dry_run: _Run) -> None:
        assert (dry_run.push.stdout, dry_run.push.returncode) == (_LINES, 0)

    def test_it_sends_nothing(self, dry_run: _Run) -> None:
        assert dry_run.writes() == []

    def test_it_leaves_the_store_file_as_it_was(self, dry_run: _Run) -> None:
        assert dry_run.after == dry_run.before


@pytest.fixture(scope="class")
def unpulled(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """A push of the store changed in every kind while Google holds Bravo retitled there."""
    for google in _account():
        google.tasks["l1"][1]["title"] = "Bravo at Google"
        folder = tmp_path_factory.mktemp("push")
        punch = machine(google, folder, _changed_store())
        push = punch("push")
        after = (folder / "state" / "store.json").read_text(encoding="utf-8")
        yield _Run(google, push, store_to_text(_changed_store()), after)


class TestWhileGoogleHoldsAChangeNotYetPulled:
    def test_it_says_in_one_line_to_pull_first_and_ends_with_one(self, unpulled: _Run) -> None:
        assert (unpulled.push.stdout, unpulled.push.returncode) == (_PULL_FIRST, 1)

    def test_it_sends_nothing(self, unpulled: _Run) -> None:
        assert unpulled.writes() == []

    def test_it_leaves_the_store_file_as_it_was(self, unpulled: _Run) -> None:
        assert unpulled.after == unpulled.before


@pytest.fixture(scope="class")
def no_login(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """A push of the store changed in every kind with no token stored."""
    for google in _account():
        folder = tmp_path_factory.mktemp("push")
        punch = machine(google, folder, _changed_store())
        (folder / "state" / "token.json").unlink()
        push = punch("push")
        after = (folder / "state" / "store.json").read_text(encoding="utf-8")
        yield _Run(google, push, store_to_text(_changed_store()), after)


class TestWithNoStoredToken:
    def test_it_says_to_run_punch_login_and_ends_with_one(self, no_login: _Run) -> None:
        assert (no_login.push.stdout, no_login.push.returncode) == (_NO_LOGIN, 1)

    def test_it_reaches_no_address(self, no_login: _Run) -> None:
        assert no_login.google.requests == []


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

    def writes_of_the_push_run_again(self) -> list[tuple[str, str]]:
        """The method and the path of each request of the push run again that writes."""
        requests = self.google.requests[self.first_requests :]
        return [(method, path) for method, path, _ in requests if method != "GET"]


@pytest.fixture(scope="class")
def pushed_twice(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_PushedTwice]:
    """A push against a stand-in that fails the seventh write, the subtask of the task list
    added, `punch status`, the push run again and `punch status` once more."""
    for google in _account(failing_write=7):
        punch = machine(google, tmp_path_factory.mktemp("push"), _changed_store())
        first = punch("push")
        between = punch("status")
        count = len(google.requests)
        yield _PushedTwice(google, first, between, count, punch("push"), punch("status"))


class TestAPushThatFailsMidwayInATaskListAdded:
    def test_it_says_in_one_line_what_was_sent_and_what_was_not_and_ends_with_one(
        self, pushed_twice: _PushedTwice
    ) -> None:
        first = pushed_twice.first
        assert (first.stdout, first.returncode) == (_LINES + _STOPPED, 1)

    def test_the_store_keeps_the_task_list_made_and_lists_the_rest(
        self, pushed_twice: _PushedTwice
    ) -> None:
        """Bravo, which exchanged places with Alpha and was kept in place, takes the position
        Google holds it at with the last request alone, so it is listed until then (S-0057)."""
        assert pushed_twice.between.stdout == (
            "~ Bravo (Errands)\n"
            "+ India (Fresh)\n"
            "~ Later on (task list)\n"
            "~ Delta now (Later on)\n"
            "- Old (task list)\n"
            "- Echo (Old)\n"
            "- Foxtrot (Old)\n"
        )

    def test_a_push_run_again_sends_the_rest_and_makes_no_second_task_list(
        self, pushed_twice: _PushedTwice
    ) -> None:
        assert pushed_twice.writes_of_the_push_run_again() == _WRITES[6:]

    def test_the_push_run_again_ends_with_the_status_zero(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.again.returncode == 0

    def test_the_subtask_is_made_under_the_task_sent_before_the_stop(
        self, pushed_twice: _PushedTwice
    ) -> None:
        assert pushed_twice.google.titles_under("list-made-1", "made-2") == ["India"]

    def test_punch_status_then_says_there_is_no_change(self, pushed_twice: _PushedTwice) -> None:
        assert pushed_twice.after.stdout == _NO_CHANGE


@pytest.fixture(scope="class")
def default_deleted(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """A push of the store with Later renamed and Errands, the default task list, deleted."""
    store = with_removed_list(with_retitled_list(_pulled_store(), 1, "Later on"), 0)
    for google in _account():
        folder = tmp_path_factory.mktemp("push")
        punch = machine(google, folder, store)
        push = punch("push")
        after = (folder / "state" / "store.json").read_text(encoding="utf-8")
        yield _Run(google, push, store_to_text(store), after)


class TestTheDefaultTaskListDeleted:
    """Each test holds the line of the refusal, so a push refused for another reason fails it."""

    def test_its_last_line_names_it_and_says_google_cannot_delete_it(
        self, default_deleted: _Run
    ) -> None:
        assert default_deleted.last_line() == _DEFAULT_REFUSED

    def test_it_ends_with_the_status_one_and_sends_nothing(self, default_deleted: _Run) -> None:
        run = default_deleted
        assert (run.last_line(), run.push.returncode, run.writes()) == (_DEFAULT_REFUSED, 1, [])

    def test_it_leaves_the_store_file_as_it_was(self, default_deleted: _Run) -> None:
        run = default_deleted
        assert (run.last_line(), run.after) == (_DEFAULT_REFUSED, run.before)


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeSaysWhatAPushSendsOfTaskLists:
    def test_that_a_push_sends_each_task_list_changed_here(self) -> None:
        assert "sends each task and each task list changed here, made here or deleted" in _README

    def test_that_a_task_list_added_is_made_at_google_before_its_tasks(self) -> None:
        assert "A task list added here is made at Google with its title alone, before" in _README

    def test_that_its_tasks_are_made_in_the_task_list_google_made(self) -> None:
        assert "its tasks are then made in the task list Google made" in _README

    def test_that_a_task_list_renamed_is_sent_with_its_title_alone(self) -> None:
        assert "A task list renamed here is sent with its title alone" in _README

    def test_that_a_task_list_deleted_is_one_request_after_every_other_change(self) -> None:
        assert "is deleted at Google with one request, after every other change" in _README

    def test_that_a_task_list_gone_at_google_is_taken_as_deleted(self) -> None:
        assert "A task list Google says is already gone, 404 or 410, is taken as deleted" in _README

    def test_the_line_that_refuses_the_default_task_list(self) -> None:
        assert f"`{_DEFAULT_REFUSED}`" in _README

    def test_that_a_push_run_again_makes_no_second_task_list(self) -> None:
        assert "makes the rest of its tasks in it and no second task list" in _README

    def test_that_the_order_of_the_task_lists_is_not_sent(self) -> None:
        assert "The order of the task lists is kept on this machine alone and is not" in _README

    def test_that_no_kind_of_change_is_left_not_built(self) -> None:
        assert "is not built yet" not in _README

    def test_that_the_title_of_a_task_list_is_sent(self) -> None:
        assert "`punch push` sends the title of a task and the title of a task list" in _README

    def test_that_a_task_list_made_here_is_made_by_punch_push(self) -> None:
        assert "until `punch push` makes it at Google" in _README
