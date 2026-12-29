"""The criterion of S-0054: punch push --dry-run shows what a push would send.

The real command runs in a subprocess with HOME and every path inside tmp_path over an invented
store, a token and a client file; the address of the tasks and the address of the renewal point
at the stand-in of `google_standin` on the loopback, which answers the task lists and tasks of an
invented account and records the method, the path and the body of every request. It answers no
request that writes. No test reaches Google or opens a browser.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from google_standin import LISTS, Google, machine, serving

from punchlist.demo import demo_store
from punchlist.store import (
    Store,
    StoredList,
    store_to_text,
    with_added_list,
    with_added_task,
    with_moved_down_task,
    with_removed_task,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_CHANGES = (
    "+ Echo (Errands)\n"
    "~ Alpha now (Errands)\n"
    "~ Bravo (Errands)\n"
    "- Charlie (Errands)\n"
    "+ Fresh (task list)\n"
    "~ Delta (Later)\n"
    "~ Foxtrot (Later)\n"
)
_NOT_SENT = "Nothing pushed: sending to Google is not built yet.\n"
_STOPPED_AT_THE_FIRST = (
    "Push stopped: 0 changes sent, 6 not sent, the first of them + Echo (Errands): HTTP 500"
)
_PULL_FIRST = "Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first.\n"
_NEVER_PULLED = (
    "Nothing pushed: no pull is recorded in this store to compare with. Run punch pull first.\n"
)
_NO_LOGIN = "No login is stored. Run punch login first.\n"
_NO_CHANGE = "No change since the last pull.\n"
_NOT_READ = "Nothing pushed: the task lists and tasks of Google could not be read: HTTP 500"


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ERRANDS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
_LATER = (_task("e", "Delta", "10"), _task("f", "Foxtrot", "20"))
_ACCOUNT = {"l1": "Errands", "l2": "Later"}
_TASKS = {"l1": _ERRANDS, "l2": _LATER}
_CHANGED_AT_GOOGLE = {
    "l1": (replace(_ERRANDS[0], title="Alpha at Google"), *_ERRANDS[1:]),
    "l2": _LATER,
}


def _pulled_store() -> Store:
    """Two task lists as a pull leaves them: each holds the base of its tasks."""
    return Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _ERRANDS, based_tasks(_ERRANDS), "Errands"),
            StoredList(TaskList("l2", "Later", ""), _LATER, based_tasks(_LATER), "Later"),
        )
    )


def _changed_store() -> Store:
    """The pulled store after a task added, a task deleted, a title edited, a task marked done,
    a task moved and a task list added, each made the way the view makes it."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha now")
    store = with_toggled_task(store, 0, 1)
    store = with_removed_task(store, 0, 1)
    store = with_added_task(store, 0, 0, title="Echo", task_id="local-echo", below=True)
    store = with_moved_down_task(store, 1, 0)
    return with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)


@dataclass
class _Run:
    google: Google
    store_path: Path
    before: str
    result: subprocess.CompletedProcess[str]

    def ended_with(self, status: int) -> bool:
        """Whether the command ended with that exit status."""
        return self.result.returncode == status

    def left_the_store_as_it_was(self, status: int) -> bool:
        """Whether the command ended with that status and no byte of the store file is changed."""
        after = self.store_path.read_text(encoding="utf-8")
        return self.ended_with(status) and after == self.before

    def sent_no_write(self, status: int) -> bool:
        """Whether the command ended with that status and asked the stand-in nothing but reads."""
        return self.ended_with(status) and not self.google.writes_made()

    def sent_no_request(self, status: int) -> bool:
        """Whether the command ended with that status and the stand-in was asked nothing."""
        return self.ended_with(status) and self.google.requests == []

    def read_the_task_lists(self, status: int) -> bool:
        """Whether the command ended with that status and read the task lists of the stand-in."""
        read = [(method, path) for method, path, _ in self.google.requests]
        return self.ended_with(status) and ("GET", LISTS) in read


def _push(
    google: Google, folder: Path, store: Store, *arguments: str, with_token: bool = True
) -> _Run:
    """Run `punch push` with the arguments over the store, the addresses of the tasks and of the
    renewal pointed at the stand-in of `google`, with a token and a client file or with none."""
    punch = machine(google, folder, store)
    if not with_token:
        (folder / "config" / "client.json").unlink()
        (folder / "state" / "token.json").unlink()
    before = store_to_text(store)
    result = punch("push", *arguments)
    return _Run(google, folder / "state" / "store.json", before, result)


class TestADryRunWhileGoogleHoldsWhatTheLastPullStored:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _push(google, tmp_path, _changed_store(), "--dry-run")

    def test_it_prints_the_lines_of_punch_status(self, ran: _Run) -> None:
        assert ran.result.stdout == _CHANGES

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.ended_with(0)

    def test_it_reads_the_task_lists_of_google(self, ran: _Run) -> None:
        assert ran.read_the_task_lists(0)

    def test_it_sends_nothing(self, ran: _Run) -> None:
        assert ran.sent_no_write(0)

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(0)


class TestAPushWhoseFirstWriteIsRefused:
    """The stand-in answers the first write with 500, so a push stops at its first request."""

    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS, failing_write=1, failing_answer=None):
            yield _push(google, tmp_path, _changed_store())

    def test_it_prints_the_lines_and_the_line_of_a_push_stopped_at_the_first(
        self, ran: _Run
    ) -> None:
        assert ran.result.stdout.startswith(_CHANGES + _STOPPED_AT_THE_FIRST)

    def test_the_exit_status_is_one(self, ran: _Run) -> None:
        assert ran.ended_with(1)

    def test_it_sends_one_write_alone(self, ran: _Run) -> None:
        assert [method for method, _, _ in ran.google.writes_made()] == ["POST"]

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(1)


class TestWhileGoogleHoldsAChangeNotYetPulled:
    @pytest.fixture(params=[("--dry-run",), ()], ids=["a dry run", "a push"])
    def ran(self, request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _CHANGED_AT_GOOGLE):
            yield _push(google, tmp_path, _changed_store(), *request.param)

    def test_it_says_in_one_line_to_pull_first(self, ran: _Run) -> None:
        assert ran.result.stdout == _PULL_FIRST

    def test_the_exit_status_is_one(self, ran: _Run) -> None:
        assert ran.ended_with(1)

    def test_it_sends_nothing(self, ran: _Run) -> None:
        assert ran.sent_no_write(1)

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(1)


class TestWithNoStoredToken:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _push(google, tmp_path, _changed_store(), "--dry-run", with_token=False)

    def test_it_says_to_run_punch_login(self, ran: _Run) -> None:
        assert ran.result.stdout == _NO_LOGIN

    def test_it_reaches_no_address(self, ran: _Run) -> None:
        assert ran.sent_no_request(1)

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(1)


class TestAStoreNeverPulled:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _push(google, tmp_path, demo_store(), "--dry-run")

    def test_it_says_in_one_line_to_pull_first(self, ran: _Run) -> None:
        assert ran.result.stdout == _NEVER_PULLED

    def test_it_reaches_no_address(self, ran: _Run) -> None:
        assert ran.sent_no_request(1)

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(1)


class TestAStoreWithNoChange:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS):
            yield _push(google, tmp_path, _pulled_store(), "--dry-run")

    def test_it_says_so_in_one_line(self, ran: _Run) -> None:
        assert ran.result.stdout == _NO_CHANGE

    def test_it_reaches_no_address(self, ran: _Run) -> None:
        assert ran.sent_no_request(0)


class TestAReadOfGoogleThatFails:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for google in serving(_ACCOUNT, _TASKS, failing_answer=None, failing_read=3):
            yield _push(google, tmp_path, _changed_store(), "--dry-run")

    def test_it_says_in_one_line_that_google_could_not_be_read(self, ran: _Run) -> None:
        assert ran.result.stdout.startswith(_NOT_READ)

    def test_it_prints_one_line(self, ran: _Run) -> None:
        assert ran.result.stdout.count("\n") == 1

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was(1)


_README = " ".join(
    (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8").split()
)


class TestTheReadmeHoldsTheSectionOnThePush:
    def test_its_heading(self) -> None:
        assert " ## The push of the changes made here " in _README

    def test_the_option_that_sends_nothing(self) -> None:
        assert "`punch push --dry-run` shows what a push would send" in _README

    def test_the_line_of_a_push_while_sending_is_not_built_is_gone(self) -> None:
        assert _NOT_SENT.strip() not in _README

    def test_the_line_of_the_refusal(self) -> None:
        assert _PULL_FIRST.strip() in _README

    def test_the_line_of_a_store_never_pulled(self) -> None:
        assert _NEVER_PULLED.strip() in _README

    def test_the_way_on_with_changes_on_both_sides(self) -> None:
        assert (
            "the way on is `punch pull --mine`, after which the push sends the versions of this "
            "machine, or `punch pull --theirs`, which takes those of Google"
        ) in _README

    def test_the_change_at_google_that_is_not_seen(self) -> None:
        assert "a change made at Google between that reading and the sending is not seen" in _README
